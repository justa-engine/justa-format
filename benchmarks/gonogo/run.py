"""Run the go / no-go tasks against a local model and write runs.jsonl.

Works with any server that speaks the OpenAI chat-completions API with tool
calls, including Ollama (``http://localhost:11434/v1``) and vLLM
(``http://localhost:8000/v1``). Standard library only.

Usage:
    python run.py --model llama3.1:8b
    python run.py --model Qwen/Qwen2.5-7B-Instruct --base-url http://localhost:8000/v1

Rules (plan section 12.2): a call that names an unknown ID or uses a claim as
its own premise is rejected; the error goes back to the model, which gets one
retry. A second consecutive rejection ends the task. Rejections are logged.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent


class TaskState:
    """Tool handling for one task. Pure: no I/O, so it can be unit tested."""

    def __init__(self, task: dict):
        self.facts = set(task["facts"])
        self.links: dict[str, list[list[str]]] = {}
        self.texts: dict[str, str] = {}
        self.answer: str | None = None
        self.claim: str | None = None
        self.rejected = 0
        self.consecutive_rejections = 0
        self.done = False

    def _known(self, ref: object) -> bool:
        return isinstance(ref, str) and (ref in self.facts or ref in self.links)

    def _premises(self, premises: object) -> list[str]:
        if not isinstance(premises, list) or not premises:
            raise ValueError("premises must be a non-empty list of IDs")
        unknown = [p for p in premises if not self._known(p)]
        if unknown:
            raise ValueError(f"unknown ID(s): {', '.join(map(str, unknown))}")
        if len(set(premises)) != len(premises):
            raise ValueError("premises must not repeat")
        return list(premises)

    def handle(self, name: str, raw_args: str | dict) -> str:
        """Apply a tool call and return the text sent back to the model."""
        try:
            args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            if not isinstance(args, dict):
                raise ValueError("arguments must be a JSON object")
            result = self._dispatch(name, args)
        except (ValueError, KeyError, TypeError) as exc:
            self.rejected += 1
            self.consecutive_rejections += 1
            msg = f"missing argument {exc}" if isinstance(exc, KeyError) else str(exc)
            if self.consecutive_rejections >= 2:
                self.done = True
                return f"ERROR: {msg}. No retries left; the task ends."
            return f"ERROR: {msg}. Fix the call and try once more."
        self.consecutive_rejections = 0
        return result

    def _dispatch(self, name: str, a: dict) -> str:
        if name == "derive":
            text = a["text"]
            if not isinstance(text, str) or not text.strip():
                raise ValueError("text must be a sentence")
            premises = self._premises(a["premises"])
            cid = f"C{len(self.links) + 1}"
            self.links[cid] = [premises]
            self.texts[cid] = text
            return cid
        if name == "add_support":
            claim = a["claim"]
            if claim not in self.links:
                raise ValueError(f"unknown claim {claim!r}")
            premises = self._premises(a["premises"])
            if claim in premises:
                raise ValueError("a claim cannot be its own premise")
            self.links[claim].append(premises)
            return f"added support to {claim}"
        if name == "finish":
            claim = a["claim"]
            if claim not in self.links:
                raise ValueError(f"unknown claim {claim!r}")
            self.answer, self.claim, self.done = str(a["answer"]), claim, True
            return "done"
        raise ValueError(f"unknown tool {name!r}")

    def record(self, task_id: str, model: str) -> dict:
        return {
            "id": task_id,
            "answer": self.answer or "",
            "claim": self.claim,
            "links": self.links,
            "texts": self.texts,
            "rejected": self.rejected,
            "model": model,
        }


def user_message(task: dict) -> str:
    facts = "\n".join(f"{k}: {v}" for k, v in task["facts"].items())
    return f"Facts:\n{facts}\n\nQuestion: {task['q']}"


def chat(base_url: str, api_key: str, payload: dict, timeout: float) -> dict:
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
    )
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read())
        except TimeoutError:
            if attempt:
                raise
            print("request timed out; retrying once", file=sys.stderr)
    raise AssertionError("unreachable")


def run_task(task: dict, args: argparse.Namespace, system: str, tools: list) -> tuple[dict, list]:
    state = TaskState(task)
    messages: list[dict] = [{"role": "system", "content": system}, {"role": "user", "content": user_message(task)}]
    nudged = False
    for _ in range(args.max_turns):
        payload = {"model": args.model, "messages": messages, "tools": tools, "temperature": args.temperature}
        if args.seed is not None:
            payload["seed"] = args.seed
        reply = chat(args.base_url, args.api_key, payload, args.timeout)["choices"][0]["message"]
        calls = reply.get("tool_calls") or []
        messages.append({k: v for k, v in reply.items() if k in ("role", "content", "tool_calls")})
        if not calls:
            if nudged:
                break
            nudged = True
            messages.append({"role": "user", "content": "Use the tools. Call finish when done."})
            continue
        for call in calls:
            fn = call.get("function", {})
            result = state.handle(fn.get("name", ""), fn.get("arguments", "{}"))
            messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": result})
            if state.done:
                break
        if state.done:
            break
    return state.record(task["id"], args.model), messages


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--model", required=True)
    p.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL", "http://localhost:11434/v1"))
    p.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY", "local"))
    p.add_argument("--tasks", default=str(HERE / "tasks.jsonl"))
    p.add_argument("--out", default="runs.jsonl")
    p.add_argument("--log-dir", help="write each task's full transcript here")
    p.add_argument("--temperature", type=float, default=0.0)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--max-turns", type=int, default=30)
    p.add_argument("--timeout", type=float, default=300.0)
    p.add_argument("--resume", action="store_true", help="keep finished tasks in --out and run only the rest")
    args = p.parse_args()

    system = (HERE / "prompt.txt").read_text(encoding="utf-8")
    tools = json.loads((HERE / "tools.json").read_text(encoding="utf-8"))
    tasks = [json.loads(line) for line in Path(args.tasks).read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.log_dir:
        Path(args.log_dir).mkdir(parents=True, exist_ok=True)

    finished: set[str] = set()
    if args.resume and Path(args.out).exists():
        lines = Path(args.out).read_text(encoding="utf-8").splitlines()
        finished = {json.loads(line)["id"] for line in lines if line.strip()}
    rejected = 0
    with open(args.out, "a" if finished else "w", encoding="utf-8") as out:
        for task in tasks:
            if task["id"] in finished:
                continue
            start = time.time()
            try:
                record, messages = run_task(task, args, system, tools)
            except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as exc:
                print(f"{task['id']}: request failed: {exc}", file=sys.stderr)
                record, messages = TaskState(task).record(task["id"], args.model), []
                record["error"] = str(exc)
            record["seconds"] = round(time.time() - start, 1)
            rejected += record["rejected"]
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            out.flush()
            if args.log_dir:
                (Path(args.log_dir) / f"{task['id']}.json").write_text(json.dumps(messages, indent=1), encoding="utf-8")
            print(f"{task['id']}: answer={record['answer']!r} claim={record['claim']} rejected={record['rejected']}")
    print(f"rejected tool calls: {rejected}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

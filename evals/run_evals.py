import json
import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from lmnr import evaluate

DATA_FOLDER = Path(__file__).parent / "data"

# Run two cases at a time so we stay under the Gemini free tier's per-minute
# request limit.
CONCURRENCY = 2


def load_dataset(name: str) -> list[dict]:
    return json.loads((DATA_FOLDER / f"{name}.json").read_text())


def _run_case(case: dict, executor, evaluators: dict) -> tuple[dict, dict | None, list[tuple[str, float]], Exception | None]:
    try:
        output = executor(case["data"])
        case_scores: list[tuple[str, float]] = []
        for evaluator in evaluators.values():
            for name, score in evaluator(output, case["target"]).items():
                case_scores.append((name, score))
        return case, output, case_scores, None
    except Exception as error:
        return case, None, [], error


# Run evaluations using Laminar or print results locally.
def run_evals(
    group_name: str,
    data: list[dict],
    executor,
    evaluators: dict,
) -> None:
    if os.environ.get("LMNR_PROJECT_API_KEY"):
        evaluate(
            data=data,
            executor=executor,
            evaluators=evaluators,
            group_name=group_name,
            concurrency_limit=CONCURRENCY,
        )
        return

    print(
        f"\n{group_name} "
        "(no LMNR_PROJECT_API_KEY, so the results stay here)\n",
        flush=True,
    )

    scores = defaultdict(list)
    errors = 0

    with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
        results = pool.map(lambda case: _run_case(case, executor, evaluators), data)
        for case, output, case_scores, error in results:
            if error is not None:
                errors += 1
                print(
                    f"  ERROR  {case['data']['prompt']!r} -> {error}",
                    flush=True,
                )
                continue

            picked = ", ".join(output["tool_names"]) or "no tool"
            for name, score in case_scores:
                scores[name].append(score)
                mark = "pass" if score == 1 else "FAIL"
                print(
                    f"  {mark}  {name} {score:.2f}  "
                    f"{case['data']['prompt']!r} -> {picked}",
                    flush=True,
                )

    print()
    for name, values in scores.items():
        print(
            f"  {name}: {sum(values) / len(values):.2f} "
            f"average over {len(values)} cases"
        )
    if errors:
        print(f"  errors: {errors} case(s) failed to run")

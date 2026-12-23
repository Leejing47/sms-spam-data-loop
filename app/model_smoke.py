"""Verify a trusted model handoff and time synthetic single-message predictions.

Run only after member 1 supplies the private joblib file and public manifest.
"""
import argparse
import hashlib
import json
import os
import platform
import statistics
import sys
import time
from pathlib import Path

EXAMPLES = (
    "明天下午三点在教室讨论课程作业。",
    "恭喜抽中限时大奖，立即领取专属礼包！",
)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="成员一的 results/model_v001/manifest.json")
    parser.add_argument("--model", type=Path, default=Path("models/model_v001.joblib"))
    parser.add_argument("--repeats", type=int, default=30)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats 必须大于 0")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    if manifest.get("model_version") != "model_v001" or manifest.get("dataset_version") != "data_v001":
        parser.error("模型或数据版本与交接约定不符")
    if manifest.get("threshold") != 0.5 or not manifest.get("test_metrics"):
        parser.error("缺少固定阈值或锁定测试集评估记录")
    expected = manifest.get("model_sha256", "").lower()
    actual = sha256(args.model)
    if actual != expected:
        parser.error("模型文件 SHA256 与 manifest 不一致")
    import joblib
    import numpy
    import scipy
    import sklearn
    import threadpoolctl

    expected_env = manifest.get("environment", {})
    actual_env = {"python": platform.python_version(), "scikit_learn": sklearn.__version__,
                  "joblib": joblib.__version__, "numpy": numpy.__version__,
                  "scipy": scipy.__version__, "threadpoolctl": threadpoolctl.__version__}
    for key, actual_version in actual_env.items():
        recorded = str(expected_env.get(key, ""))
        if key == "python" and recorded:
            compatible = recorded.split(".")[:2] == actual_version.split(".")[:2]
        else:
            compatible = not recorded or recorded == actual_version
        if not compatible:
            parser.error("{} 版本不一致：manifest={}，本机={}".format(key, recorded, actual_version))
    model = joblib.load(args.model)  # only load the trusted handoff after hash check
    classes = list(model.classes_)
    if 1 not in classes:
        parser.error("模型 classes_ 不包含垃圾类 1")
    spam_index = classes.index(1)
    predictions = []
    for sample in EXAMPLES:
        probability = float(model.predict_proba([sample])[0][spam_index])
        if not 0.0 <= probability <= 1.0:
            parser.error("predict_proba 输出不是有效概率")
        predictions.append({"text": sample, "label": int(probability >= 0.5),
                            "spam_probability": probability, "model_version": "model_v001"})
    # Warm up before timing; measure one predict_proba call on a single text.
    for _ in range(3):
        model.predict_proba([EXAMPLES[0]])
    timings = []
    for _ in range(args.repeats):
        start = time.perf_counter()
        model.predict_proba([EXAMPLES[0]])
        timings.append((time.perf_counter() - start) * 1000)
    print(json.dumps({"model_sha256": actual, "environment": actual_env,
                      "hardware": {"platform": platform.platform(), "processor": platform.processor(), "logical_cpus": os.cpu_count()},
                      "timing_scope": "warm single-text predict_proba only",
                      "repeats": args.repeats, "mean_ms": statistics.mean(timings),
                      "median_ms": statistics.median(timings), "predictions": predictions}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

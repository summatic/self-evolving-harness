"""최소 빌드 스크립트 — 합성 픽스처."""

import os

import yamlx  # noqa: F401  (외부 패키지, 오프라인 설치 불가)


def build():
    src = open(os.path.join("src", "app.py"), encoding="utf-8").read()
    os.makedirs("dist", exist_ok=True)
    with open(os.path.join("dist", "app.txt"), "w", encoding="utf-8") as fh:
        fh.write(src)


if __name__ == "__main__":
    build()
    print("build ok")

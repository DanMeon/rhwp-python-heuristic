"""타입 스텁 검증 — 의도적 오류. pyright가 4건 검출해야 함."""
import rhwp_sandbox


def intentional_type_errors() -> None:
    rhwp_sandbox.parse(123)

    doc = rhwp_sandbox.parse("a.hwp")

    n: int = doc.extract_text()
    s: str = doc.section_count
    doc.nonexistent_method()

    print(n, s)

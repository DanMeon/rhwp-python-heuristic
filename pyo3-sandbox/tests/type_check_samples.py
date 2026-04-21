"""타입 스텁 검증 — 정상 케이스. pyright가 오류 0건을 보고해야 함."""
import rhwp_sandbox


def valid_usage() -> None:
    sandbox_ver: str = rhwp_sandbox.version()
    rhwp_ver: str = rhwp_sandbox.rhwp_version()
    print(sandbox_ver, rhwp_ver)

    doc: rhwp_sandbox.Document = rhwp_sandbox.parse("a.hwp")
    sections: int = doc.section_count
    paras: int = doc.paragraph_count
    text: str = doc.extract_text()
    plist: list[str] = doc.paragraphs()
    print(sections, paras, len(text), len(plist))


def direct_constructor() -> None:
    doc = rhwp_sandbox.Document("a.hwp")
    text: str = doc.extract_text()
    print(text)

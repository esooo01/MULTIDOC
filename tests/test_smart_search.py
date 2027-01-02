from src.legal.assistant import smart_search


class FakeLLM:
    is_available = True

    def analyze_text(self, system, user):
        return "MADDE 6098 344\nMADDE 6098 99999\nARA kira bedeli"


def test_ai_suggestion_is_read_from_local_corpus():
    found = smart_search("oturduğum dairenin parası çok pahalandı", FakeLLM())
    assert found[0][:2] == ("6098", "MADDE 344")
    assert all("99999" not in number for _, number, _ in found)

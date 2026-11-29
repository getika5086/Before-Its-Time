import pytest

from bit import download as dl


SAMPLE = {
    "count": 1,
    "bulkDataProductBag": [{
        "productIdentifier": "pvgpatdis",
        "productFileBag": {"fileDataBag": [
            {"fileName": "g_patent.tsv.zip", "fileSize": 100, "fileDownloadURI": "https://x/g_patent.tsv.zip", "fileReleaseDate": "2026-09-30"},
            {"fileName": "g_cpc_current.tsv.zip", "fileSize": "250", "fileDownloadURI": "https://x/g_cpc_current.tsv.zip", "fileReleaseDate": "2026-09-30"},
            {"fileName": "g_cpc_current.tsv.zip", "fileDownloadURI": "https://x/old.zip", "fileReleaseDate": "2026-03-31"},
        ]},
    }],
}


def test_find_files_walks_nested_json():
    files = dl.find_files(SAMPLE)
    assert [f.name for f in files] == ["g_patent.tsv.zip", "g_cpc_current.tsv.zip", "g_cpc_current.tsv.zip"]
    assert files[1].size == 250
    assert files[2].size is None


def test_pick_newest_matching():
    f = dl.pick(dl.find_files(SAMPLE), "g_cpc_current")
    assert f.url == "https://x/g_cpc_current.tsv.zip"


def test_pick_no_match_exits():
    with pytest.raises(SystemExit):
        dl.pick(dl.find_files(SAMPLE), "g_claims")


def test_missing_key_gives_clear_message(monkeypatch, tmp_path):
    monkeypatch.delenv("USPTO_API_KEY", raising=False)
    monkeypatch.setattr(dl, "ROOT", tmp_path)
    with pytest.raises(SystemExit, match="No ODP API key"):
        dl.api_key()


def test_key_read_from_dotenv(monkeypatch, tmp_path):
    monkeypatch.delenv("USPTO_API_KEY", raising=False)
    monkeypatch.setattr(dl, "ROOT", tmp_path)
    (tmp_path / ".env").write_text('OTHER=1\nUSPTO_API_KEY="test-key"\n')
    assert dl.api_key() == "test-key"

from pathlib import Path


def test_cleaning_a_chosen_cache_folder_keeps_the_other_files_in_it(driver, tmp_path):
    d = driver()
    chosen = tmp_path / "media"
    chosen.mkdir()
    mine = chosen / "holiday.mov"
    mine.write_bytes(b"x" * 4096)
    d.run("prefs.set", values={"cacheFolder": str(chosen)})
    folder = Path(d.run("prefs.cacheInfo")["folder"])
    assert folder != chosen and chosen in folder.parents
    (folder / "preview").mkdir(parents=True, exist_ok=True)
    (folder / "preview" / "frame.png").write_bytes(b"y" * 4096)
    out = d.run("prefs.cleanCache", all=True)
    assert out["removed"] == 1 and out["files"] == 0
    assert mine.read_bytes() == b"x" * 4096


def test_a_folder_already_named_for_the_cache_is_used_as_it_is(driver, tmp_path):
    d = driver()
    chosen = tmp_path / "Formencoder Cache"
    d.run("prefs.set", values={"cacheFolder": str(chosen)})
    assert Path(d.run("prefs.cacheInfo")["folder"]) == chosen

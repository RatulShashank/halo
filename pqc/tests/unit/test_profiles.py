import pathlib
import sys

import pytest

sys.path[:0] = [str(pathlib.Path(__file__).parents[2] / "eval")]
import generate  # noqa: E402
import profiles  # noqa: E402

ROOT = pathlib.Path(__file__).parents[3]


def test_the_submitted_family_is_the_default_and_keeps_its_own_format():
    assert profiles.GPTOSS.key == "gptoss" and not profiles.GPTOSS.native
    assert generate.BASE == "openai/gpt-oss-20b"
    assert profiles.GPTOSS.attention == "eager"  # the checkpoint's neutralised sinks need it


def test_every_family_names_a_training_config_that_exists_and_a_known_model():
    for profile in profiles.PROFILES.values():
        assert profile.config_path.is_file(), profile.config
        text = profile.config_path.read_text(encoding="utf-8")
        assert f"model_name_or_path: {profile.base}" in text


def test_a_native_family_trains_with_its_own_chat_template():
    for profile in profiles.PROFILES.values():
        text = profile.config_path.read_text(encoding="utf-8")
        assert ("chat_template:" in text) is (not profile.native)


def test_a_reply_ends_at_the_models_own_stop_token():
    decode = lambda ids: "".join(map(chr, ids))  # noqa: E731
    assert generate.parse_native([72, 105, 9], {9}, decode) == ("Hi", "stop")
    assert generate.parse_native([72, 105], {9}, decode) == ("Hi", "length")
    assert generate.parse_native([9, 72], {9, 10}, decode) == ("", "stop")


def test_unknown_family_is_refused():
    with pytest.raises(SystemExit):
        profiles.get("llama")


def test_other_families_never_train_on_the_exam_or_the_old_run_names():
    for profile in profiles.PROFILES.values():
        text = profile.config_path.read_text(encoding="utf-8")
        assert "exam" not in text
        assert "run3" not in text


def test_gemma_scoring_prompt_drops_the_empty_thought_block_that_training_rows_lack():
    assert profiles.GEMMA4.prompt_tail == "<|channel>thought\n<channel|>"
    assert profiles.GPTOSS.prompt_tail == "" and profiles.MINISTRAL3.prompt_tail == ""

from pathlib import Path

import pytest

from mflux.cli.parser.parsers import CommandLineParser


class OutputParser:
    @staticmethod
    def parse(monkeypatch: pytest.MonkeyPatch, *argv: str, upscale: str | None = None):
        parser = CommandLineParser()
        parser.add_general_arguments()
        parser.add_model_arguments(require_model_arg=False)
        if upscale:
            parser.add_seedvr2_upscale_arguments()
            argv = ("--image-path", upscale, *argv)
        else:
            parser.add_image_generator_arguments()
            argv = ("--prompt", "x", *argv)
        parser.add_output_arguments()
        monkeypatch.setattr("sys.argv", ["mflux-test", *argv])
        return parser.parse_args()


@pytest.mark.fast
@pytest.mark.parametrize(
    ("output", "message"),
    [
        ("portrait", "has no file extension"),
        ("", "has no file extension"),
        ("portrait.v2", "'.v2', which is not an image format"),
        ("shot{1}.png", "cannot fill in"),
        ("shot{name}.png", "cannot fill in"),
        ("shot{seed[0]}.png", "cannot fill in"),
        ("shot{.png", "cannot fill in"),
        ("shot_{image_name}.png", "cannot fill in"),
        ("not_a_folder/shot.png", "is not a writable folder"),
    ],
)
def test_unusable_output_is_rejected_at_parse_time(monkeypatch, tmp_path, capsys, output, message):
    monkeypatch.chdir(tmp_path)
    Path("not_a_folder").touch()
    with pytest.raises(SystemExit) as exc_info:
        OutputParser.parse(monkeypatch, "--output", output)
    assert exc_info.value.code == 2
    assert message in capsys.readouterr().err


@pytest.mark.fast
def test_read_only_folder_is_rejected_at_parse_time(monkeypatch, tmp_path, capsys):
    # Patched instead of chmod: root can write to a 0o555 folder.
    monkeypatch.setattr("mflux.cli.parser.parsers.os.access", lambda path, mode: Path(path) != tmp_path)
    with pytest.raises(SystemExit):
        OutputParser.parse(monkeypatch, "--output", str(tmp_path / "new" / "shot.png"))
    assert "is not a writable folder" in capsys.readouterr().err


@pytest.mark.fast
@pytest.mark.parametrize("output", ["shot.png", "shot.JPG", "shot.webp", "new/dir/{seed}/shot.png", "shot{{1}}.png"])
def test_usable_output_is_kept(monkeypatch, tmp_path, output):
    monkeypatch.chdir(tmp_path)
    assert OutputParser.parse(monkeypatch, "--output", output).output == output
    assert list(tmp_path.iterdir()) == []


@pytest.mark.fast
@pytest.mark.parametrize(
    ("image_path", "output"), [("photo.png", "big_{image_name}_{seed}.png"), (".", "{image_name}.png")]
)
def test_upscale_commands_accept_the_image_name_placeholder(monkeypatch, tmp_path, image_path, output):
    monkeypatch.chdir(tmp_path)
    assert OutputParser.parse(monkeypatch, "--output", output, upscale=image_path).output == output


@pytest.mark.fast
def test_the_real_seed_decides_which_folder_is_checked(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    Path("0").touch()
    assert OutputParser.parse(monkeypatch, "--seed", "42", "--output", "{seed}/shot.png").output == "{seed}/shot.png"

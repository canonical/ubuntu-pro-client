from features.tools.suite.__main__ import main


class TestMain:
    def test_valid_suite_exits_zero(self, tmp_path, capsys):
        features = tmp_path / "features"
        features.mkdir()
        (features / "a.feature").write_text(
            "Feature: F\n"
            "  Scenario Outline: S\n"
            "    Given x\n"
            "    Examples:\n"
            "      | release | machine_type |\n"
            "      | noble   | lxd-vm       |\n"
        )
        assert main([str(tmp_path)]) == 0
        assert capsys.readouterr().out == "1 features OK\n"

    def test_problems_are_printed_and_exit_nonzero(self, tmp_path, capsys):
        features = tmp_path / "features"
        features.mkdir()
        (features / "a.feature").write_text(
            "Feature: F\n  Scenario: S\n    Given x\n"
        )
        assert main([str(tmp_path)]) == 1
        captured = capsys.readouterr()
        assert captured.out.startswith("features/a.feature:2: ")
        assert captured.err == "1 problem(s) found\n"

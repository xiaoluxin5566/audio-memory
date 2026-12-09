import os
from pathlib import Path

import pytest

from audio_memory.config import (
    AppPaths,
    AppProfile,
    RuntimeConfig,
    RuntimeConfigurationError,
    UnsafeDevelopmentPathError,
    UnsupportedPlatformError,
    assert_supported_platform,
)


def test_runtime_config_preserves_production_defaults(tmp_path: Path) -> None:
    config = RuntimeConfig.from_environment(
        home=tmp_path / "home", project_root=tmp_path / "repo", environ={}
    )

    assert config.profile is AppProfile.PRODUCTION
    assert config.paths.root == tmp_path / "home/Library/Application Support/AudioMemory"
    assert config.paths.models == config.paths.root / "models"
    assert config.port == 8765
    assert config.keychain_service == "Audio Memory"
    assert config.report_pipeline == "daily_insights_v1"
    assert config.beta8_search_provider == "kimi"
    assert config.beta8_search_model == "kimi-k2.6"


def test_runtime_config_accepts_beta8_pipeline_and_independent_search(tmp_path: Path) -> None:
    config = RuntimeConfig.from_environment(
        home=tmp_path / "home", project_root=tmp_path / "repo",
        environ={
            "AUDIO_MEMORY_REPORT_PIPELINE": "beta8_multi_scene_v1",
            "AUDIO_MEMORY_BETA8_SEARCH_PROVIDER": "kimi",
            "AUDIO_MEMORY_BETA8_SEARCH_MODEL": "kimi-k3",
        },
    )
    assert config.report_pipeline == "beta8_multi_scene_v1"
    assert config.beta8_search_provider == "kimi"
    assert config.beta8_search_model == "kimi-k3"


def test_runtime_config_accepts_indexed_beta8_pipeline(tmp_path: Path) -> None:
    config = RuntimeConfig.from_environment(
        home=tmp_path / "home",
        project_root=tmp_path / "repo",
        environ={"AUDIO_MEMORY_REPORT_PIPELINE": "beta8_indexed_scene_v2"},
    )

    assert config.report_pipeline == "beta8_indexed_scene_v2"


def test_runtime_config_accepts_p1_p5_beta8_pipeline(tmp_path: Path) -> None:
    config = RuntimeConfig.from_environment(
        home=tmp_path / "home",
        project_root=tmp_path / "repo",
        environ={"AUDIO_MEMORY_REPORT_PIPELINE": "beta8_p1_p5_v1"},
    )

    assert config.report_pipeline == "beta8_p1_p5_v1"


@pytest.mark.parametrize(
    "environ",
    [
        {"AUDIO_MEMORY_BETA8_SEARCH_PROVIDER": "kimi"},
        {"AUDIO_MEMORY_BETA8_SEARCH_MODEL": "kimi-k3"},
    ],
)
def test_runtime_config_rejects_half_specified_beta8_search_binding(
    tmp_path: Path, environ: dict[str, str]
) -> None:
    with pytest.raises(RuntimeConfigurationError, match="must be configured together"):
        RuntimeConfig.from_environment(
            home=tmp_path / "home",
            project_root=tmp_path / "repo",
            environ=environ,
        )


def test_runtime_config_rejects_unknown_report_pipeline(tmp_path: Path) -> None:
    with pytest.raises(RuntimeConfigurationError, match="AUDIO_MEMORY_REPORT_PIPELINE"):
        RuntimeConfig.from_environment(
            home=tmp_path / "home", project_root=tmp_path / "repo",
            environ={"AUDIO_MEMORY_REPORT_PIPELINE": "future"},
        )


def test_runtime_config_uses_data_root_override_for_default_model_root(
    tmp_path: Path,
) -> None:
    data_root = tmp_path / "custom-data"

    config = RuntimeConfig.from_environment(
        home=tmp_path / "home",
        project_root=tmp_path / "repo",
        environ={"AUDIO_MEMORY_DATA_ROOT": str(data_root)},
    )

    assert config.paths.root == data_root.resolve()
    assert config.paths.models == (data_root / "models").resolve()


def test_runtime_config_uses_isolated_development_defaults(tmp_path: Path) -> None:
    config = RuntimeConfig.from_environment(
        home=tmp_path / "home",
        project_root=tmp_path / "repo",
        environ={"AUDIO_MEMORY_PROFILE": "development"},
    )

    assert config.profile is AppProfile.DEVELOPMENT
    assert config.paths.root == (tmp_path / "repo/.runtime/dev").resolve()
    assert config.paths.models == (
        tmp_path / "home/Library/Application Support/AudioMemory/models"
    ).resolve()
    assert config.paths.models_writable is False
    assert config.port == 8766
    assert config.keychain_service == "Audio Memory Dev"


@pytest.mark.parametrize("profile", ["staging", "Development", "PRODUCTION"])
def test_runtime_config_rejects_unknown_or_case_mismatched_profile(
    tmp_path: Path, profile: str
) -> None:
    with pytest.raises(RuntimeConfigurationError, match="AUDIO_MEMORY_PROFILE"):
        RuntimeConfig.from_environment(
            home=tmp_path / "home",
            project_root=tmp_path / "repo",
            environ={"AUDIO_MEMORY_PROFILE": profile},
        )


@pytest.mark.parametrize("port", ["not-a-number", "0", "65536", "-1"])
def test_runtime_config_rejects_invalid_port_before_creating_directories(
    tmp_path: Path, port: str
) -> None:
    data_root = tmp_path / "data"

    with pytest.raises(RuntimeConfigurationError, match="AUDIO_MEMORY_PORT"):
        RuntimeConfig.from_environment(
            home=tmp_path / "home",
            project_root=tmp_path / "repo",
            environ={
                "AUDIO_MEMORY_PROFILE": "development",
                "AUDIO_MEMORY_PORT": port,
                "AUDIO_MEMORY_DATA_ROOT": str(data_root),
            },
        )

    assert not data_root.exists()


def test_runtime_config_rejects_blank_keychain_service_before_creating_directories(
    tmp_path: Path,
) -> None:
    data_root = tmp_path / "data"

    with pytest.raises(RuntimeConfigurationError, match="AUDIO_MEMORY_KEYCHAIN_SERVICE"):
        RuntimeConfig.from_environment(
            home=tmp_path / "home",
            project_root=tmp_path / "repo",
            environ={
                "AUDIO_MEMORY_PROFILE": "development",
                "AUDIO_MEMORY_DATA_ROOT": str(data_root),
                "AUDIO_MEMORY_KEYCHAIN_SERVICE": "  \t",
            },
        )

    assert not data_root.exists()


@pytest.mark.parametrize(
    ("profile", "opposite_service"),
    (
        ("development", "Audio Memory"),
        ("production", "Audio Memory Dev"),
    ),
)
def test_runtime_config_rejects_the_opposite_protected_keychain_namespace_before_writes(
    tmp_path: Path, profile: str, opposite_service: str
) -> None:
    data_root = tmp_path / "data"

    with pytest.raises(RuntimeConfigurationError, match="Keychain service"):
        RuntimeConfig.from_environment(
            home=tmp_path / "home",
            project_root=tmp_path / "repo",
            environ={
                "AUDIO_MEMORY_PROFILE": profile,
                "AUDIO_MEMORY_DATA_ROOT": str(data_root),
                "AUDIO_MEMORY_KEYCHAIN_SERVICE": opposite_service,
            },
        )

    assert not data_root.exists()


@pytest.mark.parametrize("profile", ["production", "development"])
def test_runtime_config_allows_a_safe_custom_keychain_namespace(
    tmp_path: Path, profile: str
) -> None:
    data_root = tmp_path / profile
    model_root = data_root / "models"

    config = RuntimeConfig.from_environment(
        home=tmp_path / "home",
        project_root=tmp_path / "repo",
        environ={
            "AUDIO_MEMORY_PROFILE": profile,
            "AUDIO_MEMORY_DATA_ROOT": str(data_root),
            "AUDIO_MEMORY_MODEL_ROOT": str(model_root),
            "AUDIO_MEMORY_KEYCHAIN_SERVICE": "Audio Memory Test Fixture",
        },
    )

    assert config.keychain_service == "Audio Memory Test Fixture"
    assert not data_root.exists()


def test_runtime_config_accepts_explicit_path_service_and_port_overrides(
    tmp_path: Path,
) -> None:
    data_root = tmp_path / "custom-data"
    model_root = data_root / "custom-models"

    config = RuntimeConfig.from_environment(
        home=tmp_path / "home",
        project_root=tmp_path / "repo",
        environ={
            "AUDIO_MEMORY_PROFILE": "development",
            "AUDIO_MEMORY_DATA_ROOT": str(data_root),
            "AUDIO_MEMORY_MODEL_ROOT": str(model_root),
            "AUDIO_MEMORY_KEYCHAIN_SERVICE": "  Audio Memory Test  ",
            "AUDIO_MEMORY_PORT": "9012",
        },
    )

    assert config.paths.root == data_root.resolve()
    assert config.paths.models == model_root.resolve()
    assert config.paths.models_writable is True
    assert config.keychain_service == "Audio Memory Test"
    assert config.port == 9012
    assert not data_root.exists()
    assert not model_root.exists()


def test_app_paths_are_all_under_local_application_support(tmp_path: Path) -> None:
    paths = AppPaths.from_home(tmp_path)

    root = tmp_path / "Library" / "Application Support" / "AudioMemory"
    assert paths.root == root
    assert paths.database == root / "audio-memory.sqlite3"
    assert paths.runtime == root / "runtime"
    assert paths.lock == root / "runtime" / "audio-memory.lock"
    assert paths.feedback == root / "意见反馈"
    assert paths.staging == root / "staging"


def test_ensure_directories_creates_private_local_directories(tmp_path: Path) -> None:
    paths = AppPaths.from_home(tmp_path)

    paths.ensure_directories()

    for directory in paths.required_directories:
        assert directory.is_dir()
        assert directory.stat().st_mode & 0o777 == 0o700


def test_development_directory_setup_never_mutates_shared_models(tmp_path: Path) -> None:
    shared = tmp_path / "production/models"
    paths = AppPaths.from_roots(
        tmp_path / "repo/.runtime/dev", shared, models_writable=False
    )

    paths.ensure_directories()

    assert paths.root.is_dir()
    assert not shared.exists()
    assert shared not in paths.required_directories


def test_development_writable_paths_stay_under_its_data_root(tmp_path: Path) -> None:
    data_root = tmp_path / "repo/.runtime/dev"
    paths = AppPaths.from_roots(
        data_root, tmp_path / "production/models", models_writable=False
    )

    writable_paths = (
        paths.database,
        paths.runtime,
        paths.lock,
        paths.feedback,
        paths.staging,
        paths.audio,
        paths.prompts,
        paths.local_session,
    )

    assert all(path.is_relative_to(data_root) for path in writable_paths)


def test_development_config_rejects_data_root_ancestor_of_production(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    requested_root = home / "Library/Application Support"
    production_root = requested_root / "AudioMemory"

    with pytest.raises(UnsafeDevelopmentPathError):
        RuntimeConfig.from_environment(
            home=home,
            project_root=tmp_path / "repo",
            environ={
                "AUDIO_MEMORY_PROFILE": "development",
                "AUDIO_MEMORY_DATA_ROOT": str(requested_root),
            },
        )

    assert not requested_root.exists()
    assert not production_root.exists()


def test_development_config_rejects_symlinked_data_root_ancestor_of_production(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    resolved_root = home / "Library/Application Support"
    resolved_root.mkdir(parents=True, mode=0o755)
    symlink = tmp_path / "development-link"
    symlink.symlink_to(resolved_root, target_is_directory=True)
    production_root = resolved_root / "AudioMemory"

    with pytest.raises(UnsafeDevelopmentPathError):
        RuntimeConfig.from_environment(
            home=home,
            project_root=tmp_path / "repo",
            environ={
                "AUDIO_MEMORY_PROFILE": "development",
                "AUDIO_MEMORY_DATA_ROOT": str(symlink),
            },
        )

    assert symlink.is_symlink()
    assert resolved_root.stat().st_mode & 0o777 == 0o755
    assert not production_root.exists()


@pytest.mark.parametrize("development_root", ["exact", "child"])
def test_development_config_rejects_data_roots_in_production(
    tmp_path: Path, development_root: str
) -> None:
    home = tmp_path / "home"
    production_root = home / "Library/Application Support/AudioMemory"
    requested_root = (
        production_root
        if development_root == "exact"
        else production_root / "staging/development"
    )

    with pytest.raises(UnsafeDevelopmentPathError):
        RuntimeConfig.from_environment(
            home=home,
            project_root=tmp_path / "repo",
            environ={
                "AUDIO_MEMORY_PROFILE": "development",
                "AUDIO_MEMORY_DATA_ROOT": str(requested_root),
            },
        )

    assert not requested_root.exists()


def test_development_config_rejects_symlinked_data_root_in_production(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    production_root = home / "Library/Application Support/AudioMemory"
    production_root.mkdir(parents=True)
    symlink = tmp_path / "development-link"
    symlink.symlink_to(production_root, target_is_directory=True)
    requested_root = symlink / "development"

    with pytest.raises(UnsafeDevelopmentPathError):
        RuntimeConfig.from_environment(
            home=home,
            project_root=tmp_path / "repo",
            environ={
                "AUDIO_MEMORY_PROFILE": "development",
                "AUDIO_MEMORY_DATA_ROOT": str(requested_root),
            },
        )

    assert not requested_root.exists()
    assert not (production_root / "development").exists()


def test_development_config_rejects_case_variant_of_production_before_writes(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    production_root = home / "Library/Application Support/AudioMemory"
    requested_root = home / "Library/Application Support/audiomemory/development"

    with pytest.raises(UnsafeDevelopmentPathError, match="正式数据目录重叠"):
        RuntimeConfig.from_environment(
            home=home,
            project_root=tmp_path / "repo",
            environ={
                "AUDIO_MEMORY_PROFILE": "development",
                "AUDIO_MEMORY_DATA_ROOT": str(requested_root),
            },
        )

    assert not production_root.exists()
    assert not requested_root.exists()


def test_development_config_rejects_macos_users_firmlink_alias_before_writes() -> None:
    users = Path("/Users")
    data_users = Path("/System/Volumes/Data/Users")
    if not users.exists() or not data_users.exists() or not users.samefile(data_users):
        pytest.skip("requires the macOS /Users data-volume firmlink")

    sentinel = "__audio_memory_isolation_test_path_that_must_not_exist__"
    home = users / sentinel
    aliased_production_root = (
        data_users / sentinel / "Library/Application Support/AudioMemory"
    )
    assert not home.exists()
    assert not aliased_production_root.exists()

    with pytest.raises(UnsafeDevelopmentPathError, match="正式数据目录重叠"):
        RuntimeConfig.from_environment(
            home=home,
            project_root=users / sentinel / "project",
            environ={
                "AUDIO_MEMORY_PROFILE": "development",
                "AUDIO_MEMORY_DATA_ROOT": str(aliased_production_root),
            },
        )

    assert not home.exists()
    assert not aliased_production_root.exists()


def test_development_config_rejects_nested_runtime_symlink_outside_data_root(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    data_root = tmp_path / "repo/.runtime/dev"
    outside = tmp_path / "outside-runtime"
    data_root.mkdir(parents=True)
    outside.mkdir()
    (data_root / "runtime").symlink_to(outside, target_is_directory=True)

    with pytest.raises(UnsafeDevelopmentPathError, match="派生可写路径"):
        RuntimeConfig.from_environment(
            home=home,
            project_root=tmp_path / "repo",
            environ={"AUDIO_MEMORY_PROFILE": "development"},
        )

    assert not (outside / "audio-memory.lock").exists()
    assert not (outside / "local-web-security.sqlite3").exists()


def test_development_config_rejects_hardlinked_production_database_before_writes(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    production_root = home / "Library/Application Support/AudioMemory"
    production_root.mkdir(parents=True)
    production_database = production_root / "audio-memory.sqlite3"
    production_database.write_bytes(b"production database sentinel")
    production_identity = production_database.stat()

    development_root = tmp_path / "repo/.runtime/dev"
    development_root.mkdir(parents=True)
    os.link(production_database, development_root / "audio-memory.sqlite3")

    with pytest.raises(UnsafeDevelopmentPathError, match="硬链接"):
        RuntimeConfig.from_environment(
            home=home,
            project_root=tmp_path / "repo",
            environ={"AUDIO_MEMORY_PROFILE": "development"},
        )

    assert production_database.read_bytes() == b"production database sentinel"
    assert production_database.stat().st_ino == production_identity.st_ino
    assert not (development_root / "runtime").exists()


def test_development_config_rejects_nested_symlink_in_writable_tree(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    development_root = tmp_path / "repo/.runtime/dev"
    protected_target = tmp_path / "production-feedback"
    (development_root / "意见反馈").mkdir(parents=True)
    protected_target.mkdir()
    (development_root / "意见反馈/2026-08-19").symlink_to(
        protected_target, target_is_directory=True
    )

    with pytest.raises(UnsafeDevelopmentPathError, match="符号链接"):
        RuntimeConfig.from_environment(
            home=home,
            project_root=tmp_path / "repo",
            environ={"AUDIO_MEMORY_PROFILE": "development"},
        )

    assert not any(protected_target.iterdir())


def test_development_config_rejects_special_file_in_writable_tree(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    development_root = tmp_path / "repo/.runtime/dev"
    development_root.mkdir(parents=True)
    os.mkfifo(development_root / "unexpected.pipe")

    with pytest.raises(UnsafeDevelopmentPathError, match="普通文件"):
        RuntimeConfig.from_environment(
            home=home,
            project_root=tmp_path / "repo",
            environ={"AUDIO_MEMORY_PROFILE": "development"},
        )


def test_development_config_allows_symlinks_only_inside_explicit_model_cache(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    development_root = tmp_path / "repo/.runtime/dev"
    model_root = development_root / "models"
    blob = model_root / "blobs/model.bin"
    snapshot = model_root / "snapshots/revision/model.bin"
    blob.parent.mkdir(parents=True)
    blob.write_bytes(b"isolated model fixture")
    snapshot.parent.mkdir(parents=True)
    snapshot.symlink_to(blob)

    config = RuntimeConfig.from_environment(
        home=home,
        project_root=tmp_path / "repo",
        environ={
            "AUDIO_MEMORY_PROFILE": "development",
            "AUDIO_MEMORY_MODEL_ROOT": str(model_root),
        },
    )

    assert config.paths.models == model_root.resolve()
    assert config.paths.models_writable is True
    assert snapshot.is_symlink()


def test_development_config_rejects_model_cache_symlink_outside_cache(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    development_root = tmp_path / "repo/.runtime/dev"
    model_root = development_root / "models"
    snapshot = model_root / "snapshots/revision/model.bin"
    protected_model = tmp_path / "production-model.bin"
    snapshot.parent.mkdir(parents=True)
    protected_model.write_bytes(b"production model fixture")
    snapshot.symlink_to(protected_model)

    with pytest.raises(UnsafeDevelopmentPathError, match="模型缓存符号链接"):
        RuntimeConfig.from_environment(
            home=home,
            project_root=tmp_path / "repo",
            environ={
                "AUDIO_MEMORY_PROFILE": "development",
                "AUDIO_MEMORY_MODEL_ROOT": str(model_root),
            },
        )

    assert protected_model.read_bytes() == b"production model fixture"


@pytest.mark.parametrize("model_subpath", ["models", "audio"])
def test_development_config_rejects_explicit_production_model_roots(
    tmp_path: Path, model_subpath: str
) -> None:
    home = tmp_path / "home"
    production_root = home / "Library/Application Support/AudioMemory"
    requested_data_root = tmp_path / "repo/.runtime/dev"

    with pytest.raises(UnsafeDevelopmentPathError):
        RuntimeConfig.from_environment(
            home=home,
            project_root=tmp_path / "repo",
            environ={
                "AUDIO_MEMORY_PROFILE": "development",
                "AUDIO_MEMORY_DATA_ROOT": str(requested_data_root),
                "AUDIO_MEMORY_MODEL_ROOT": str(production_root / model_subpath),
            },
        )

    assert not requested_data_root.exists()


def test_platform_guard_rejects_non_arm64(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("audio_memory.config.platform.system", lambda: "Darwin")
    monkeypatch.setattr("audio_memory.config.platform.machine", lambda: "x86_64")

    with pytest.raises(UnsupportedPlatformError, match="Apple Silicon"):
        assert_supported_platform()


def test_platform_guard_accepts_macos_arm64(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("audio_memory.config.platform.system", lambda: "Darwin")
    monkeypatch.setattr("audio_memory.config.platform.machine", lambda: "arm64")

    assert_supported_platform()

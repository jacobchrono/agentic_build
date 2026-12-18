"""Exercise both symbolic links and Windows link types without changing OS policy."""

import os

import pytest


@pytest.fixture(params=["symlink", "ntfs"] if os.name == "nt" else ["symlink"])
def private_link(request, tmp_path):
    def create(alias, target):
        if request.param == "symlink":
            try:
                alias.symlink_to(target, target_is_directory=target.is_dir())
            except OSError as error:
                if os.name != "nt" or error.winerror != 1314:
                    raise
                pytest.skip("Windows requires symlink privileges (1314). NTFS cases run separately.")
            assert alias.is_symlink()
        elif target.is_dir():
            import _winapi

            _winapi.CreateJunction(str(target), str(alias))
            assert alias.is_junction()
        else:
            # Hard links require an existing file. Keep the public tree empty.
            if not target.exists():
                target = tmp_path / "external-file"
                target.touch()
            alias.hardlink_to(target)
            assert alias.samefile(target)

    return create

# hummbl-pydeps

HUMMBL plans to curate Python dependencies by capability for nakedagent and
other fleet runtimes. **No dependency sets or installable extras are published
in this repository yet.** The local checker helps reviewers evaluate proposed
pip requirements files. It uses only the Python standard library.

## Check a proposed file

Run the checker from a trusted checkout with Python 3.11 or later. Replace
`proposed.txt` with the path to a regular file. The checker reads one file,
does not invoke pip and makes no network requests.

```sh
python -I -S scripts/check_pins.py proposed.txt
```

A successful result confirms the **format only**. It cannot establish
publisher identity, verify the bytes of a wheel, detect vulnerable versions
or prove that all transitive dependencies are present.

The checker accepts a small subset of [pip requirements files](https://pip.pypa.io/en/stable/reference/requirements-file-format/).

- Use a separate file per target. List each [normalized project name](https://packaging.python.org/en/latest/specifications/name-normalization/)
  once, including every transitive dependency. At least one entry is required.
- Write `project==1.2.3` followed by one or more `--hash=sha256:<digest>`
  options. Use numeric release segments with an optional `.postN` suffix.
  Each digest must have 64 lowercase hexadecimal digits.
- Use printable ASCII and spaces. A space followed by a backslash at the end
  of a line continues an entry between tokens. Blank lines and full-line
  comments are allowed between entries. Omit encoding declarations from
  all comments, regardless of line endings.
- Ranges, wildcards, extras, environment markers, editable installs, URLs,
  local paths, includes and index options are outside this format.

Exit code `0` means the format passed. Code `1` means invalid contents.
Code `2` means an argument or file access error. Diagnostics identify the
line when possible and omit file contents.

## Verify a candidate set

1. Record the capability and target Python, OS and architecture. Review each
   upstream project, release, wheel filename, license and relevant advisories.
   Confirm hashes against independent release evidence. A hash supplied in the
   same PR as the proposed file needs corroboration.
2. Review the wheel metadata and dependency list. Use a fresh environment
   matching the target, with network access disabled and only the reviewed
   wheels in a local directory. Run the format check first.
3. Run a [pip dry run](https://pip.pypa.io/en/stable/cli/pip_install/) with
   [hash checking](https://pip.pypa.io/en/stable/topics/secure-installs/) to
   check the selected wheels and dependency resolution. The following POSIX
   example assumes a local `wheels/` directory and a reviewed `proposed.txt`.

```sh
PIP_CONFIG_FILE=/dev/null python -I -m pip --isolated --disable-pip-version-check --no-cache-dir \
  install --dry-run --ignore-installed --no-index --find-links=./wheels \
  --only-binary=:all: --require-hashes -r proposed.txt
```

Resolve unexpected projects, versions, sources or missing hashes before
distribution. Record the results per target in the PR. Keep private registry
details and raw logs out of public review.

## Tests

Pull requests and pushes to `main` run the checker tests on Linux with Python
3.11 through 3.14. The tests use synthetic pin files. Review proposed files
and verify wheel contents separately as described above.

Run the offline tests from the repository root.

```sh
python -I -S -m unittest discover -s tests -v
```

[Report security issues privately](SECURITY.md).

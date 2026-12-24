# Publishing to PyPI

Nothing has been published. These steps need your own accounts and tokens.

**Name check:** on 24 December 2026, `https://pypi.org/pypi/dialogue-qa/json` returned 404,
so no project was listed under that name. This does not reserve it, and PyPI can
still reject a name it considers too similar to another.

1. Register at https://test.pypi.org and https://pypi.org (separate accounts). Verify your email and enable two-factor authentication.
2. Create an API token on each. The first upload needs an account-wide token.
3. Push the code to GitHub and confirm the tests workflow passes.
4. Build from a clean checkout:
   ```bash
   python -m pip install --upgrade build twine
   rm -rf dist
   python -m build
   python -m twine check dist/*
   ```
5. Upload to TestPyPI. Username `__token__`, password your TestPyPI token:
   ```bash
   python -m twine upload --repository testpypi dist/*
   ```
6. Test the install in a new virtual environment:
   ```bash
   pip install --index-url https://test.pypi.org/simple/ dialogue-qa==0.4.0
   dialogue-qa --help
   ```
7. Upload to PyPI with your PyPI token: `python -m twine upload dist/*`
8. Replace the account-wide token with one limited to this project.
9. Tag the release: `git tag v0.4.0 && git push origin v0.4.0`

Never commit a token. A version's files cannot be replaced after upload; raise the version instead.

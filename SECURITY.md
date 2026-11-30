# Security Policy

## Supported versions

Security fixes are applied to the current default branch. Older releases and
historical branches are supported only when explicitly documented in this
repository.

## Dependency audit

The lockfile describes the development and test environment. Home Assistant
provides its own runtime dependencies when it loads the integration.

To check the locked packages against PyPI's advisory data, run:

```sh
requirements=$(git rev-parse --git-path dependency-audit.txt)
uv export --locked --no-emit-project --output-file "$requirements" >/dev/null &&
  uvx --python 3.14 --from pip-audit==2.10.1 pip-audit \
    --disable-pip --require-hashes --vulnerability-service pypi -r "$requirements"
```

The November 2026 update moved the test environment to Home Assistant 2026.11.3.
An audit of the lockfile went from 85 findings in six packages to zero. The
PyJWT advisory for CVE-2026-103001 leaves the patched-version field empty and
lists versions 2.11.0 through 2.13.0 as affected. The locked PyJWT 2.15.1 is
outside that range and copies the caller's options before changing them.
[PyJWT advisory](https://osv.dev/vulnerability/PYSEC-2026-4146) ·
[PyJWT 2.15.1 source](https://github.com/jpadilla/pyjwt/blob/2.15.1/jwt/api_jwt.py)

## Reporting a vulnerability

Do not disclose suspected vulnerabilities, credentials, tokens, personal data,
or exploit details in a public issue.

For public repositories, use **Security → Report a vulnerability** on GitHub.
For private repositories, contact the repository owner through the established
private project channel. Include the affected component, reproduction steps,
impact, and any suggested mitigation.

Reports are acknowledged and triaged as soon as practical. Please allow time
for investigation and a coordinated fix before public disclosure.

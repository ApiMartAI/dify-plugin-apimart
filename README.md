# APIMart model provider for Dify

The [plugin guide](apimart/README.md) covers model IDs, setup, key access checks and per-request output limits. See the [privacy notice](apimart/PRIVACY.md) before using real prompts.

## Develop and test

Use Python 3.12 and the Dify plugin CLI. From the repository root, run the following commands in a clean environment.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r apimart/requirements.txt
python -B tests/check_dify.py
dify plugin package ./apimart -o apimart-0.0.1.difypkg
```

The tests load the real Dify Python SDK and use simulated HTTP responses. They do not need a key or consume model credits. Keep environments, generated files and credentials outside the `apimart` directory.

## Test in Dify

Use a development workspace. Follow the [Dify remote debugging guide](https://docs.dify.ai/en/develop-plugin/features-and-specs/plugin-types/remote-debug-a-plugin) with the environment values from your workspace, then run `python -B -m main` from `apimart/` in the activated environment. Alternatively, use local package installation in a test deployment that already permits unsigned development packages. Keep production signature checks enabled.

Follow the [setup steps](apimart/README.md#setup). Verify that an unavailable model cannot be saved. With an authorized key, check that the model saves without sending a prompt. Validate both response modes, token usage and the estimated limit in a test workflow. Live generations can incur API costs. Remove the test model and revoke its dedicated key when finished.

See the [Marketplace validation instructions](https://docs.dify.ai/en/develop-plugin/publishing/marketplace-listing/submit-plugin-to-marketplace) for package checks before distribution.

## What and why

<!-- One or two sentences. Link the issue if there is one: "Closes #N". -->

## Checklist

- [ ] One change, with a test for every change in behaviour
- [ ] `make check`, `make lint`, `opfence catalog validate` and `opfence test` pass
- [ ] It fails closed: when unsure, the operation is `unknown`, never `read`
- [ ] No real token, key or account id in fixtures, tests or this description
- [ ] The docs match the code

For a catalog rule:

- [ ] A fixture and a primary source (API reference, schema or source code)
- [ ] If the provider's files are generated, the script in `tools/catalog-gen` changed too

## Not tested

<!-- Anything you could not check, such as another operating system or a live API. "Nothing" is fine. -->

# droidkit

Creates a new Android Jetpack Compose project from The Droid Kit template: every module and the agentic tooling, renamed to your package, bootstrapped and checked.

```bash
uv tool install "git+https://github.com/waminiyi/The-Droid-Kit#subdirectory=cli"
droidkit new MyApp --name "My App" --package com.acme.myapp
```

Missing values are asked interactively. `droidkit new --help` lists every option.
New projects only: the target folder must be missing or empty.

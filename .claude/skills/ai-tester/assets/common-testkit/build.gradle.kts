plugins {
    id("monorepo.python-lib")
}

// This library is also a pytest plugin (entry point pytest11). Loaded at start-up, it would be
// imported before coverage starts and its import-time lines would count as missed; its own unit
// tests therefore disable the auto-loaded copy and exercise it through pytester instead.
tasks.named<Exec>("unitTest") {
    environment("PYTEST_ADDOPTS", "-p no:common_testkit")
}

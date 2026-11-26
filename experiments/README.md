# Experiments and legacy diagnostics

These scripts are preserved as reference, separate from maintained runtime code and
the automated test suite. They can require hardware, cloud keys, user input, extra
dependencies or old paths. Some voice tests still target the former llama.cpp API
and are not compatible with the current Hugging Face classifier.

Only `tests/` is collected by pytest. Review and adapt an experiment before running
it; it is not a supported runtime entry point. The original copies remain in PFA.

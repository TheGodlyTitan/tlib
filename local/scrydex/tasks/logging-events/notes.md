Currently logging is done by levels, so an event being logged is determained by
the level that the logger is at. An event cannot change the log level.

A consquience of this is missing enum members are logged as a warning, and can
flush the termainal with a bunch of warnings to the EU. this should be be togglable

A way to do this is with a improved logging configuration, EU can configure the logging
themselves, or just use the default logging. Presets should be available (Default/Debug)
so maintainers/contributers to the SDK can have a debugable preset to use.

**Events**
- `unknown_enum_value`
- `cache_refresh`
- `cache_retrival`
etc.
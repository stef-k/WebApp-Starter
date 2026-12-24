"""Comments for the generated settings reference, never runtime values."""

CORE_HELP = {
    ("app", "id"): "Stable developer-chosen ID (1–64 letters, digits, underscores or hyphens; starts with a letter/digit). Set in app/defaults.toml, not in local settings.toml.",
    ("app", "name"): "Application display name. Non-empty string; administrators may override it.",
    ("server", "host"): "Listening hostname or IP without a scheme, brackets or port. Use ::1 for IPv6 loopback. 127.0.0.1 = this host only; 0.0.0.0 = all IPv4 interfaces. Restrict LAN access with the firewall.",
    ("server", "port"): "HTTP listening port, integer 1–65535. Choose an unused port.",
    ("server", "threads"): "Number of Waitress worker threads, integer 1–64.",
    ("server", "open_browser"): "true opens the local browser after the server binds; false leaves the browser closed; the server prints the URL. Use false for unattended services.",
    ("features", "database"): "true enables app-owned SQLite and migrations; false disables the business database. Named accounts use a separate store.",
    ("features", "uploads"): "true enables private local attachments and requires database = true. false preserves existing files and metadata.",
    ("features", "authentication"): "true enables the selected authentication mode; false disables login. Protected routes remain closed; apps may require authentication.",
    ("uploads", "max_file_size_mb"): "Maximum size of each new file in MiB (integer 1–100). Restart to apply. Existing attachments remain available.",
    ("authentication", "mode"): '"password" uses one administrator password; "accounts" uses named Admin, Editor and Viewer accounts. Ignored when authentication is disabled.',
    ("authentication", "require_login"): "true requires login for ordinary pages and assets; false allows anonymous access to otherwise open views. Route-specific role checks still apply.",
    ("authentication", "session_minutes"): "Signed-in session lifetime, integer 1–1440 minutes. Named-account sessions also expire on server restart and account changes.",
    ("authentication", "secure_cookie"): "true sends session cookies only over HTTPS (use with a trusted HTTPS reverse proxy); false permits HTTP. HTTP does not protect credentials or cookies in transit.",
    ("authentication", "track_last_login"): "Named accounts only. Set true to show administrators the latest successful sign-in (UTC). False stops tracking and hides saved times without erasing them.",
    ("database", "filename"): "Local business database filename ending .sqlite or .db; 1–81 stem characters (letters/digits/underscore/dot/hyphen, starting alphanumeric). Choose before first initialization; do not rename a live database.",
    ("paths", "static"): "Public asset folder relative to app/. Use forward slashes on all platforms. Must not overlap templates or private data; cannot be an absolute path or escape app/.",
    ("paths", "templates"): "Template folder relative to app/. Use forward slashes on all platforms. Must not overlap static assets or private data; cannot escape app/.",
}

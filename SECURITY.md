# Security

Please avoid posting sensitive details in public issues. Use GitHub's **Security → Report a vulnerability** if enabled. If unavailable, open a minimal issue requesting a private contact channel without including exploit details, system logs or credentials.

Run the GUI as a regular user. The Debian package installs a separate process helper and Polkit action. System services use systemd authorization. For reports involving permissions, specify the desktop session, version and expected authorization behavior. Never include passwords, private keys or authentication tokens.


"""The variables only the user changes beyond JIG's own, and those the engine reads from its own
process environment (docs/architecture/deployment/settings.md#jigs-environment), for
`environment.py`."""

from __future__ import annotations

# What a run or an agent can't set either, whatever its case
# (docs/architecture/deployment/settings.md#from-a-workflow): what loads code into the programs
# JIG runs (the loader's, interpreters', shells' start-up files, OpenSSL's modules, glibc's
# converters), where they find programs and their settings (PATH, HOME), where they connect and
# whom they trust (proxies, certificates, the TLS key log), Git's and SSH's own, where packages and
# models come from, and Ollama's address. The user still sets them, in Preferences.
GUARDED_PREFIXES = (
    *("LD_", "DYLD_", "PYTHON", "PERL5", "RUBY", "NODE_", "GIT_", "SSH_", "SSL_CERT_"),
    *("OPENSSL_", "PIP_", "UV_"),
)
GUARDED_SUFFIXES = ("_PROXY",)
GUARDED = frozenset(
    {
        *("PATH", "PATHEXT", "COMSPEC", "HOME", "USERPROFILE", "XDG_CONFIG_HOME", "BASH_ENV"),
        *("ENV", "ZDOTDIR", "PROMPT_COMMAND", "GCONV_PATH", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS"),
        *("REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "SSLKEYLOGFILE", "HF_ENDPOINT", "OLLAMA_HOST"),
    }
)


def guarded(name: str) -> bool:
    """One a run or an agent can't set, nor remove or reset: only the user changes it."""
    upper = name.upper()
    return (
        upper in GUARDED or upper.startswith(GUARDED_PREFIXES) or upper.endswith(GUARDED_SUFFIXES)
    )


# What the engine reads from its own process environment, so Preferences' values reach it there
# too: JIG's own, the time zone (schedules, local times), and the proxies and certificates its own
# connections take (httpx reads them as it connects). A run or an agent changes none of them but
# the time zone, which only moves the engine's clock.
ENGINE_READS_EXACT = frozenset({"TZ", "SSL_CERT_FILE", "SSL_CERT_DIR"})


def engine_reads(name: str) -> bool:
    """One the engine reads from its own process environment, where Preferences' value goes too."""
    upper = name.upper()
    own = upper.startswith("JIG_")
    return own or upper in ENGINE_READS_EXACT or upper.endswith(GUARDED_SUFFIXES)

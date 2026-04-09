"use client";

import { useEffect, useState, type FormEvent } from "react";
import { PersistedBoard } from "@/components/PersistedBoard";
import { api, ApiError } from "@/lib/api";

type AuthStatus = "loading" | "anonymous" | "authenticated";
type AuthMode = "login" | "register";

const defaultCredentials = {
  username: "",
  password: "",
};

export const AuthApp = () => {
  const [authStatus, setAuthStatus] = useState<AuthStatus>("loading");
  const [authMode, setAuthMode] = useState<AuthMode>("login");
  const [credentials, setCredentials] = useState(defaultCredentials);
  const [errorMessage, setErrorMessage] = useState("");
  const [currentUser, setCurrentUser] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  useEffect(() => {
    let isActive = true;

    const loadSession = async () => {
      try {
        const session = await api.getSession();
        if (!isActive) {
          return;
        }

        if (session.authenticated) {
          setCurrentUser(session.username);
          setAuthStatus("authenticated");
          return;
        }

        setCurrentUser(null);
        setAuthStatus("anonymous");
      } catch {
        if (!isActive) {
          return;
        }
        setCurrentUser(null);
        setAuthStatus("anonymous");
        setErrorMessage("Unable to reach the local sign-in service.");
      }
    };

    loadSession();

    return () => {
      isActive = false;
    };
  }, []);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setIsSubmitting(true);
    setErrorMessage("");

    try {
      const payload =
        authMode === "login"
          ? await api.login(credentials.username, credentials.password)
          : await api.register(credentials.username, credentials.password);
      setCurrentUser(payload.username);
      setCredentials(defaultCredentials);
      setAuthStatus("authenticated");
    } catch (error) {
      if (error instanceof ApiError) {
        setErrorMessage(error.message);
      } else {
        setErrorMessage("Unable to complete sign-in right now.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleLogout = async () => {
    setIsLoggingOut(true);
    setErrorMessage("");

    try {
      await api.logout();
    } finally {
      setCurrentUser(null);
      setCredentials(defaultCredentials);
      setAuthStatus("anonymous");
      setIsLoggingOut(false);
    }
  };

  if (authStatus === "loading") {
    return (
      <div className="relative overflow-hidden">
        <div className="pointer-events-none absolute left-0 top-0 h-[420px] w-[420px] -translate-x-1/3 -translate-y-1/3 rounded-full bg-[radial-gradient(circle,_rgba(32,157,215,0.25)_0%,_rgba(32,157,215,0.05)_55%,_transparent_70%)]" />
        <div className="pointer-events-none absolute bottom-0 right-0 h-[520px] w-[520px] translate-x-1/4 translate-y-1/4 rounded-full bg-[radial-gradient(circle,_rgba(117,57,145,0.18)_0%,_rgba(117,57,145,0.05)_55%,_transparent_75%)]" />
        <main className="relative mx-auto flex min-h-screen max-w-[720px] items-center justify-center px-6 py-12">
          <section className="w-full rounded-[32px] border border-[var(--stroke)] bg-white/88 p-10 shadow-[var(--shadow)] backdrop-blur">
            <p className="text-xs font-semibold uppercase tracking-[0.3em] text-[var(--gray-text)]">
              Kanban Studio
            </p>
            <h1 className="mt-4 font-display text-4xl font-semibold text-[var(--navy-dark)]">
              Checking your session
            </h1>
            <p className="mt-4 max-w-xl text-sm leading-6 text-[var(--gray-text)]">
              Preparing the board and confirming whether you are already signed in.
            </p>
          </section>
        </main>
      </div>
    );
  }

  if (authStatus === "authenticated") {
    return (
      <PersistedBoard
        currentUser={currentUser ?? "user"}
        isLoggingOut={isLoggingOut}
        onLogout={handleLogout}
      />
    );
  }

  return (
    <div className="relative overflow-hidden">
      <div className="pointer-events-none absolute left-0 top-0 h-[420px] w-[420px] -translate-x-1/3 -translate-y-1/3 rounded-full bg-[radial-gradient(circle,_rgba(32,157,215,0.25)_0%,_rgba(32,157,215,0.05)_55%,_transparent_70%)]" />
      <div className="pointer-events-none absolute bottom-0 right-0 h-[520px] w-[520px] translate-x-1/4 translate-y-1/4 rounded-full bg-[radial-gradient(circle,_rgba(117,57,145,0.18)_0%,_rgba(117,57,145,0.05)_55%,_transparent_75%)]" />

      <main className="relative mx-auto flex min-h-screen max-w-[1120px] flex-col justify-center gap-10 px-6 py-12 lg:flex-row lg:items-center">
        <section className="max-w-xl">
          <p className="text-xs font-semibold uppercase tracking-[0.35em] text-[var(--gray-text)]">
            Local Kanban Workspace
          </p>
          <h1 className="mt-4 font-display text-5xl font-semibold text-[var(--navy-dark)]">
            Sign in or create a new user
          </h1>
          <p className="mt-5 text-base leading-7 text-[var(--gray-text)]">
            Each local account gets its own saved board in SQLite. Use the starter account
            or create a new one, then rename columns, move cards, and explore the board
            with the AI assistant.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <div className="rounded-full border border-[var(--stroke)] bg-white/75 px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-[var(--navy-dark)]">
              Starter account: user / password
            </div>
            <div className="rounded-full border border-[var(--stroke)] bg-white/75 px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-[var(--navy-dark)]">
              New accounts save to SQLite
            </div>
          </div>
        </section>

        <section className="w-full max-w-md rounded-[32px] border border-[var(--stroke)] bg-white/88 p-8 shadow-[var(--shadow)] backdrop-blur">
          <p className="text-xs font-semibold uppercase tracking-[0.3em] text-[var(--secondary-purple)]">
            Local Access
          </p>
          <div className="mt-6 grid grid-cols-2 gap-2 rounded-full border border-[var(--stroke)] bg-[var(--surface)] p-1">
            <button
              className={`rounded-full px-4 py-2 text-xs font-semibold uppercase tracking-[0.18em] transition ${
                authMode === "login"
                  ? "bg-[var(--secondary-purple)] text-white"
                  : "text-[var(--gray-text)] hover:text-[var(--navy-dark)]"
              }`}
              onClick={() => {
                setAuthMode("login");
                setErrorMessage("");
              }}
              type="button"
            >
              Use sign in
            </button>
            <button
              className={`rounded-full px-4 py-2 text-xs font-semibold uppercase tracking-[0.18em] transition ${
                authMode === "register"
                  ? "bg-[var(--primary-blue)] text-white"
                  : "text-[var(--gray-text)] hover:text-[var(--navy-dark)]"
              }`}
              onClick={() => {
                setAuthMode("register");
                setErrorMessage("");
              }}
              type="button"
            >
              New user
            </button>
          </div>
          <form className="mt-6 space-y-5" onSubmit={handleSubmit}>
            <label className="block">
              <span className="text-xs font-semibold uppercase tracking-[0.2em] text-[var(--gray-text)]">
                Username
              </span>
              <input
                aria-label="Username"
                autoComplete="username"
                className="mt-2 w-full rounded-2xl border border-[var(--stroke)] bg-[var(--surface-strong)] px-4 py-3 text-sm font-medium text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
                onChange={(event) =>
                  setCredentials((prev) => ({
                    ...prev,
                    username: event.target.value,
                  }))
                }
                required
                value={credentials.username}
              />
            </label>

            <label className="block">
              <span className="text-xs font-semibold uppercase tracking-[0.2em] text-[var(--gray-text)]">
                Password
              </span>
              <input
                aria-label="Password"
                autoComplete={authMode === "login" ? "current-password" : "new-password"}
                className="mt-2 w-full rounded-2xl border border-[var(--stroke)] bg-[var(--surface-strong)] px-4 py-3 text-sm font-medium text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
                onChange={(event) =>
                  setCredentials((prev) => ({
                    ...prev,
                    password: event.target.value,
                  }))
                }
                required
                type="password"
                value={credentials.password}
              />
            </label>

            {errorMessage ? (
              <p className="rounded-2xl border border-[rgba(117,57,145,0.18)] bg-[rgba(117,57,145,0.08)] px-4 py-3 text-sm text-[var(--secondary-purple)]">
                {errorMessage}
              </p>
            ) : null}

            <button
              className="w-full rounded-full bg-[var(--secondary-purple)] px-5 py-3 text-sm font-semibold uppercase tracking-[0.18em] text-white transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-70"
              disabled={isSubmitting}
              type="submit"
            >
              {isSubmitting
                ? authMode === "login"
                  ? "Signing in..."
                  : "Creating user..."
                : authMode === "login"
                  ? "Sign in"
                  : "Create user"}
            </button>
          </form>
        </section>
      </main>
    </div>
  );
};

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AuthApp } from "@/components/AuthApp";

vi.mock("@/components/PersistedBoard", () => ({
  PersistedBoard: ({
    currentUser,
    onLogout,
    isLoggingOut,
  }: {
    currentUser?: string;
    onLogout?: () => void;
    isLoggingOut?: boolean;
  }) => (
    <div>
      <h1>Kanban Studio</h1>
      <p>{currentUser}</p>
      {onLogout ? (
        <button onClick={onLogout} type="button">
          {isLoggingOut ? "Logging out..." : "Log out"}
        </button>
      ) : null}
    </div>
  ),
}));

const jsonResponse = (body: unknown, ok = true, status = 200) =>
  Promise.resolve({
    ok,
    status,
    headers: new Headers({ "Content-Type": "application/json" }),
    json: async () => body,
  } as Response);

describe("AuthApp", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("shows the login screen when the user is signed out", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => jsonResponse({ authenticated: false, username: null }))
    );

    render(<AuthApp />);

    expect(await screen.findByRole("heading", { name: /sign in or create a new user/i })).toBeInTheDocument();
    expect(screen.getByText(/starter account: user \/ password/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /use sign in/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /new user/i })).toBeInTheDocument();
  });

  it("signs in and logs out with the demo credentials", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() =>
        jsonResponse({ authenticated: false, username: null })
      )
      .mockImplementationOnce(() =>
        jsonResponse({ authenticated: true, username: "user" })
      )
      .mockImplementationOnce(() =>
        jsonResponse({ authenticated: false, username: null })
      );

    vi.stubGlobal("fetch", fetchMock);

    render(<AuthApp />);

    await screen.findByRole("heading", { name: /sign in or create a new user/i });
    await userEvent.type(screen.getByLabelText(/username/i), "user");
    await userEvent.type(screen.getByLabelText(/password/i), "password");
    await userEvent.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByRole("button", { name: /log out/i })).toBeInTheDocument();
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "/api/login",
      expect.objectContaining({
        method: "POST",
      })
    );

    await userEvent.click(screen.getByRole("button", { name: /log out/i }));

    expect(await screen.findByRole("heading", { name: /sign in or create a new user/i })).toBeInTheDocument();
    expect(fetchMock).toHaveBeenNthCalledWith(
      3,
      "/api/logout",
      expect.objectContaining({
        method: "POST",
      })
    );
  });

  it("shows an error for invalid credentials", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() =>
        jsonResponse({ authenticated: false, username: null })
      )
      .mockImplementationOnce(() =>
        jsonResponse({ detail: "Invalid credentials" }, false, 401)
      );

    vi.stubGlobal("fetch", fetchMock);

    render(<AuthApp />);

    await screen.findByRole("heading", { name: /sign in or create a new user/i });
    await userEvent.type(screen.getByLabelText(/username/i), "wrong");
    await userEvent.type(screen.getByLabelText(/password/i), "guess");
    await userEvent.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByText(/invalid credentials/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledTimes(2);
    });
  });

  it("creates a new user through the registration flow", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() =>
        jsonResponse({ authenticated: false, username: null })
      )
      .mockImplementationOnce(() =>
        jsonResponse({ authenticated: true, username: "teammate-3" })
      );

    vi.stubGlobal("fetch", fetchMock);

    render(<AuthApp />);

    await screen.findByRole("heading", { name: /sign in or create a new user/i });
    await userEvent.click(screen.getByRole("button", { name: /new user/i }));
    await userEvent.type(screen.getByLabelText(/username/i), "teammate-3");
    await userEvent.type(screen.getByLabelText(/password/i), "local-pass");
    await userEvent.click(screen.getByRole("button", { name: /^create user$/i }));

    expect(await screen.findByText("teammate-3")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "/api/register",
      expect.objectContaining({
        method: "POST",
      })
    );
  });
});

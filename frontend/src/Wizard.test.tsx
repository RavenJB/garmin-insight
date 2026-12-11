/** @vitest-environment jsdom */

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import App from "./App";

const api = vi.hoisted(() => ({
  connectGarmin: vi.fn(),
  getEnvironment: vi.fn(),
  getGarminStatus: vi.fn(),
  getSession: vi.fn(),
  getSetup: vi.fn(),
  pairSession: vi.fn(),
  savePreferences: vi.fn(),
}));

vi.mock("./lib/api", async (loadActual) => ({
  ...(await loadActual<typeof import("./lib/api")>()),
  ...api,
}));

function renderWizard() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/wizard"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

async function openPairingStep(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole("button", { name: /commencer/i }));
  await screen.findByRole("heading", { name: /vérifions votre environnement/i });
}

describe("assistant de premier lancement", () => {
  beforeEach(() => {
    api.connectGarmin.mockResolvedValue({ connected: true });
    api.getEnvironment.mockResolvedValue({
      python_version: "3.13.12",
      backend: true,
      backend_dependencies: true,
      database: true,
      frontend: true,
      frontend_mode: "serveur Vite autorisé",
    });
    api.getGarminStatus.mockResolvedValue({ connected: false });
    api.getSession.mockRejectedValue(new Error("Session absente"));
    api.getSetup.mockResolvedValue({ complete: false });
    api.pairSession.mockResolvedValue({ csrf_token: "csrf-test" });
    api.savePreferences.mockResolvedValue({ saved: true });
  });

  afterEach(() => {
    cleanup();
    vi.clearAllMocks();
    localStorage.clear();
  });

  it("explique l’architecture locale puis vérifie l’environnement", async () => {
    const user = userEvent.setup();
    renderWizard();

    expect(await screen.findByRole("heading", { name: /bienvenue dans votre laboratoire/i })).not.toBeNull();
    await openPairingStep(user);

    expect(await screen.findByText("3.13.12")).not.toBeNull();
    expect(screen.getByText("Base SQLite")).not.toBeNull();
    expect(screen.getByText("Réponse reçue sur la boucle locale.")).not.toBeNull();
  });

  it("montre l’expiration du code sans avancer dans l’assistant", async () => {
    const user = userEvent.setup();
    api.pairSession.mockRejectedValueOnce(new Error("Code de jumelage expiré"));
    renderWizard();
    await openPairingStep(user);

    await user.type(screen.getByLabelText(/code à usage unique/i), "code-expiré-123456789012345");
    await user.click(screen.getByRole("button", { name: /jumeler cet appareil/i }));

    expect((await screen.findByRole("alert")).textContent).toContain("Code de jumelage expiré");
    expect(screen.getByRole("heading", { name: /vérifions votre environnement/i })).not.toBeNull();
    expect(api.pairSession).toHaveBeenCalledOnce();
  });

  it("exige le consentement avant de tester Garmin et efface la clé après succès", async () => {
    const user = userEvent.setup();
    renderWizard();
    await openPairingStep(user);
    await user.type(screen.getByLabelText(/code à usage unique/i), "code-valide-123456789012345");
    await user.click(screen.getByRole("button", { name: /jumeler cet appareil/i }));

    await screen.findByRole("heading", { name: /connectez votre compte garmin/i });
    const key = "GCDC-test-personal-api-key";
    const input = screen.getByLabelText(/clé personnelle garmin/i);
    const saveButton = screen.getByRole("button", { name: /tester et enregistrer/i });
    expect(input.getAttribute("type")).toBe("password");
    expect((saveButton as HTMLButtonElement).disabled).toBe(true);

    await user.type(input, key);
    expect((saveButton as HTMLButtonElement).disabled).toBe(true);
    await user.click(screen.getByRole("checkbox", { name: /je consens au test/i }));
    expect((saveButton as HTMLButtonElement).disabled).toBe(false);
    await user.click(saveButton);

    await waitFor(() => expect(api.connectGarmin).toHaveBeenCalledWith(key, "csrf-test"));
    expect((input as HTMLInputElement).value).toBe("");
    expect(screen.queryByText(key)).toBeNull();
    expect((await screen.findByRole("status")).textContent).toContain("enregistrée dans le coffre-fort");
  });

  it("permet de poursuivre sans connexion Garmin jusqu’aux préférences", async () => {
    const user = userEvent.setup();
    renderWizard();
    await openPairingStep(user);
    await user.type(screen.getByLabelText(/code à usage unique/i), "code-valide-123456789012345");
    await user.click(screen.getByRole("button", { name: /jumeler cet appareil/i }));

    await screen.findByRole("heading", { name: /connectez votre compte garmin/i });
    await user.click(screen.getByRole("button", { name: /continuer sans garmin/i }));
    expect(await screen.findByRole("heading", { name: /choisissez votre approche de l’ia/i })).not.toBeNull();
    await user.click(screen.getByRole("button", { name: /^continuer/i }));
    expect(await screen.findByRole("heading", { name: /quelques repères pour commencer/i })).not.toBeNull();
    expect(screen.getByText("Renforcement")).not.toBeNull();
  });
});

import { afterEach, expect, it, vi } from "vitest";
import {
  fetchClaim,
  fetchClaims,
  fetchClaimSteps,
  fetchCustomer,
  fetchHandlers,
  fetchInstructions,
  fetchPolicy,
  formatClaimType,
  formatDecision,
  formatUsd,
  payClaim,
  signOffClaim,
  statusLabel,
} from "./api";

afterEach(() => {
  vi.unstubAllGlobals();
});

it("calls backend endpoints and formats values", async () => {
  const fetchMock = vi
    .fn()
    .mockImplementation(() => Promise.resolve(new Response("{}")));
  vi.stubGlobal("fetch", fetchMock);

  await fetchClaims();
  await fetchClaim("CLM-1001");
  await fetchClaimSteps("CLM-1001");
  await fetchPolicy("POL-2001");
  await fetchCustomer("CUS-3001");
  await fetchHandlers();
  await fetchInstructions();
  await signOffClaim("CLM-1002", "HND-01");
  await payClaim("CLM-1002", 1250);

  expect(fetchMock).toHaveBeenCalledTimes(9);
  expect(formatUsd(1250)).toBe("$1,250.00");
  expect(formatClaimType("trip_delay")).toBe("Trip Delay");
  expect(formatDecision(null)).toBe("Pending");
  expect(formatDecision("approve")).toBe("Approved");
  expect(formatDecision("decline")).toBe("Declined");
  expect(formatDecision("refer")).toBe("Referred");
  expect(statusLabel("waiting_for_sign_off")).toBe("Waiting for sign-off");
});

it("throws the backend error detail on failed responses", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Sign-off required" }), {
        status: 403,
      }),
    ),
  );
  await expect(payClaim("CLM-1002", 1250)).rejects.toThrow("Sign-off required");

  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(new Response("oops", { status: 500 })),
  );
  await expect(fetchClaims()).rejects.toThrow("Request failed (500)");
});

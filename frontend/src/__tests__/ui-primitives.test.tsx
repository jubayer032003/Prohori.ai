import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import { ProhoriLogo } from "../components/brand/ProhoriLogo";
import { ConfigDiffViewer } from "../components/ui/ConfigDiffViewer";
import { Drawer } from "../components/ui/Drawer";
import { ErrorState } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { ToastProvider } from "../components/ui/Toast";

describe("UI Primitives & Design Tokens", () => {
  it("renders distinct semantic tones for SEV-1, SEV-2, SEV-3, RESOLVED, and Pending", () => {
    render(
      <div>
        <StatusPill status="SEV-1" />
        <StatusPill status="SEV-2" />
        <StatusPill status="SEV-3" />
        <StatusPill status="RESOLVED" />
        <StatusPill status="Pending" />
      </div>,
    );
    expect(screen.getByText("SEV-1").closest("[data-tone]")).toHaveAttribute("data-tone", "danger");
    expect(screen.getByText("SEV-2").closest("[data-tone]")).toHaveAttribute("data-tone", "warning");
    expect(screen.getByText("SEV-3").closest("[data-tone]")).toHaveAttribute("data-tone", "info");
    expect(screen.getByText("RESOLVED").closest("[data-tone]")).toHaveAttribute("data-tone", "success");
    expect(screen.getByText("Pending").closest("[data-tone]")).toHaveAttribute("data-tone", "neutral");
  });

  it("switches ConfigDiffViewer between Unified and Side-by-side without inventing full YAML", () => {
    render(
      <ConfigDiffViewer
        origin="Historical Change"
        resourceKind="DestinationRule"
        resourceName="ledger-service"
        namespace="payments"
        source="gitops"
        revision="abc123456789"
        provenance="specification-derived"
        fields={[
          {
            path: ["spec", "trafficPolicy", "connectionPool", "tcp", "maxConnections"],
            operation: "modified",
            before: 200,
            after: 20,
          },
        ]}
      />,
    );
    expect(screen.getByText("Spec-derived fixture")).toBeInTheDocument();
    expect(screen.getByText("200")).toBeInTheDocument();
    expect(screen.getByText("20")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Side-by-side/i }));
    expect(screen.getByText("Field path")).toBeInTheDocument();
    expect(screen.getByText("Before")).toBeInTheDocument();
    expect(screen.getByText("After")).toBeInTheDocument();
  });

  it("closes accessible Drawer on Escape key and renders SVG ProhoriLogo", () => {
    const onClose = vi.fn();
    render(
      <ToastProvider>
        <ProhoriLogo variant="wordmark" />
        <Drawer open onClose={onClose} title="Signal Inspector">
          <p>Drawer content</p>
        </Drawer>
      </ToastProvider>,
    );
    expect(screen.getByRole("dialog", { name: "Signal Inspector" })).toBeInTheDocument();
    expect(screen.getByText("Observe · Reason · Protect")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("displays explicit HTTP 409, 503, and 401 guidance in ErrorState with Retry button", () => {
    const onRetry = vi.fn();
    const { rerender } = render(
      <ErrorState error={new ApiError(409, "Stale control version")} onRetry={onRetry} />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("HTTP 409");
    expect(screen.getByRole("alert")).toHaveTextContent("Version or authorization conflict");
    fireEvent.click(screen.getByRole("button", { name: /Retry/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);

    rerender(<ErrorState error={new ApiError(503, "Database replica transitioning")} />);
    expect(screen.getByRole("alert")).toHaveTextContent("HA replica transition");

    rerender(<ErrorState error={new ApiError(401, "Invalid operator token")} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Operator token required");
  });
});

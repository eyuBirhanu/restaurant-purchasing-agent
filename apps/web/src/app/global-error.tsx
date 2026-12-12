"use client";

/** Last resort when the whole app fails; it replaces the root layout, so it brings its own html. */
export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <html lang="en">
      <body style={{ fontFamily: "system-ui, sans-serif", display: "grid", placeItems: "center", minHeight: "100vh", margin: 0, background: "#f8fafc" }}>
        <main style={{ textAlign: "center", padding: 24 }}>
          <h1 style={{ fontSize: 20, margin: "0 0 8px" }}>Something went wrong</h1>
          <p style={{ color: "#475569", fontSize: 14 }}>Nothing was changed. Please try again.</p>
          <button onClick={reset} style={{ marginTop: 12, padding: "8px 14px", borderRadius: 6, border: 0, background: "#0e7490", color: "#fff", cursor: "pointer" }}>Try again</button>
        </main>
      </body>
    </html>
  );
}

import { createRoot } from "react-dom/client";

function Bureau() {
  return (
    <main>
      <h1>The North Pole Bureau of Financial Recovery</h1>
      <p>Offline development preview</p>
      <p>Bernard, Employee 004 · Awaiting first investigation.</p>
      <p>Potential return value unavailable</p>
    </main>
  );
}

const root = document.getElementById("root");
if (!root) throw new Error("Missing application root");
createRoot(root).render(<Bureau />);

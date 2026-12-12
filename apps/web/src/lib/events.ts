/** Small app-wide signals between components that don't share state. */
export const OPEN_AGENT = "rpa:open-agent";
export const OPEN_SEARCH = "rpa:open-search";

export function openAgent(message?: string) {
  window.dispatchEvent(new CustomEvent(OPEN_AGENT, { detail: { message } }));
}
export function openSearch() {
  window.dispatchEvent(new Event(OPEN_SEARCH));
}

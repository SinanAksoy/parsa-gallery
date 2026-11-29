// All authority comes from the host-only cookie and the current server session.
let csrf;

export async function request(path, {method = 'GET', json, file} = {}) {
  const headers = {Accept: 'application/json'};
  if (method !== 'GET') headers['X-CSRF-Token'] = csrf;
  if (json !== undefined) headers['Content-Type'] = 'application/json';
  const response = await fetch('/api/' + path, {
    method, credentials: 'same-origin', cache: 'no-store', headers,
    body: file ?? (json === undefined ? undefined : JSON.stringify(json)),
  });
  if (response.status === 204) return null;
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(result.detail || 'The gallery could not complete this request.');
    error.status = response.status;
    throw error;
  }
  if (result.csrf) csrf = result.csrf;
  return result;
}

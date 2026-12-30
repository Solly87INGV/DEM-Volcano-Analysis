// Calls to the server. Every failure becomes an Error with a readable message.

async function call(url, options) {
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new Error('The server does not answer. Check that MorphoVolc is running.');
  }
  let body = null;
  try {
    body = await response.json();
  } catch {
    // not JSON: the status tells
  }
  if (!response.ok) {
    const error = new Error((body && body.error) || `The server answered with an error (${response.status}).`);
    error.status = response.status;
    throw error;
  }
  return body;
}

const form = (fields) => {
  const data = new FormData();
  Object.entries(fields).forEach(([key, value]) => data.append(key, value));
  return data;
};

export const pause = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });

export const searchVolcanoes = (text) =>
  call(`/api/gvp/search?limit=8&q=${encodeURIComponent(text)}`).then((r) => r.results);

export const getVolcano = (number) => call(`/api/gvp/${encodeURIComponent(number)}`);

export const startRun = (file, number) =>
  call('/process', {
    method: 'POST',
    body: form({ originalFileName: file.name, vnum: number || '', demFile: file }),
  }).then((r) => r.processId);

export const getStatus = (id) => call(`/processStatus/${id}`, { cache: 'no-store' });

export const measure = (id) => call('/calculateVolume', { method: 'POST', body: form({ processId: id }) });

export const getSummary = (id) => call(`/api/summary/${id}`, { cache: 'no-store' });

export const getOutput = (id, name) => call(`/outputs/${id}/${name}`, { cache: 'no-store' });

export const saveRim = (id, feature) =>
  call(`/api/rim/${id}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(feature),
  });

export const removeRim = (id) => call(`/api/rim/${id}`, { method: 'DELETE' });

/* Run the same Python solver and independent audit as the local API in a dedicated worker. */
const publicDistribution = 'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/';
let runtimePromise;
function status(message) { self.postMessage({type: 'progress', message}); }
async function initialize() {
  status('Loading the browser computation engine…');
  const offline = new URL('vendor/pyodide/', self.location.href).href;
  const hasLocalRuntime = await fetch(offline + 'ready.json').then(async r =>
    r.ok && (await r.json()).version === '0.27.7').catch(() => false);
  const distribution = hasLocalRuntime ? offline : publicDistribution;
  importScripts(distribution + 'pyodide.js');
  const py = await loadPyodide({indexURL: distribution});
  status('Loading sparse numerical libraries…');
  await py.loadPackage(['numpy', 'scipy']);
  const dir = '/home/pyodide/gridwork';
  py.FS.mkdirTree(dir);
  for (const filename of ['solver.py', 'audit.py', 'study.py']) {
    const response = await fetch(new URL('runtime/' + filename, self.location.href));
    if (!response.ok) throw new Error('Could not load ' + filename + ' (HTTP ' + response.status + ')');
    py.FS.writeFile(dir + '/' + filename, await response.text());
  }
  await py.runPythonAsync("import sys, json\nsys.path.insert(0, '/home/pyodide/gridwork')\nfrom study import run_study");
  return py;
}
let busy = false;
self.onmessage = async ({data}) => {
  if (busy) return;
  busy = true;
  let py;
  try {
    runtimePromise ??= initialize().catch(error => { runtimePromise = undefined; throw error; });
    py = await runtimePromise;
    status('Solving AC power flows and checking electrical limits…');
    py.globals.set('_study_input', JSON.stringify([data.case, data.request]));
    const json = await py.runPythonAsync("json.dumps(run_study(*json.loads(_study_input)), allow_nan=False)");
    self.postMessage({type:'complete', result:JSON.parse(json)});
  } catch (error) {
    self.postMessage({type:'error', message:String(error.message || error)});
  } finally {
    if (py) py.globals.delete('_study_input');
    busy = false;
  }
};

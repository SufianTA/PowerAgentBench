% Execute the upstream case functions (some convert original units in code).
mp_root = getenv('MATPOWER_ROOT');
out = getenv('TRIAL_OUT');
panel = strsplit(strtrim(fileread(getenv('PANEL_FILE'))));
addpath(genpath(mp_root));
for j = 1:numel(panel)
    name = panel{j};
    prefix = fullfile(out, name);
    try
        source_file = fullfile(mp_root, 'data', [name '.m']);
        mpc = loadcase(source_file);
        save('-mat7-binary', [prefix '-source.mat'], 'mpc');
        opt = mpoption('verbose', 0, 'out.all', 0, 'pf.alg', 'NR', ...
                       'pf.enforce_q_lims', 0, 'pf.nr.max_it', 50, 'pf.tol', 1e-9);
        [results, ok] = runpf(mpc, opt);
        solution = struct('bus', results.bus, 'gen', results.gen, ...
                          'branch', results.branch, 'baseMVA', results.baseMVA);
        save('-mat7-binary', [prefix '-matpower.mat'], 'solution', 'ok');
    catch err
        fid = fopen([prefix '-matpower.error'], 'w');
        assert(fid ~= -1);
        fputs(fid, err.message);
        fclose(fid);
    end
end

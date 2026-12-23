% Load pinned, published source functions exactly as supplied. The registry uses
% only bus IDs and endpoint pairs from prior models; it never solves those models.
addpath(genpath(getenv('MATPOWER_ROOT')));
out = getenv('TRIAL_OUT');
mode = getenv('PANEL_MODE');
if strcmp(mode, 'prepare')
    historical = strsplit(strtrim(fileread(getenv('HISTORICAL_LIST'))));
    for j = 1:numel(historical)
        name = historical{j};
        mpc = loadcase(fullfile(getenv('MATPOWER_ROOT'), 'data', name));
        bus_ids = mpc.bus(:, 1);
        endpoints = mpc.branch(:, 1:2);
        save('-mat7-binary', fullfile(out, 'historical', [name '.mat']), 'bus_ids', 'endpoints');
    end
    names = strsplit(strtrim(fileread(getenv('PANEL_FILE'))));
    for j = 1:numel(names)
        name = names{j};
        try
            mpc = loadcase(fullfile(getenv('PGLIB_ROOT'), [name '.m']));
            save('-mat7-binary', fullfile(out, [name '-source.mat']), 'mpc');
        catch err
            fid = fopen(fullfile(out, [name '-source.error']), 'w');
            fputs(fid, err.message);
            fclose(fid);
        end
    end
else
    name = getenv('PANEL_CASE');
    load(fullfile(out, [name '-source.mat']), 'mpc');
    opt = mpoption('verbose', 0, 'out.all', 0, 'pf.alg', 'NR', ...
                   'pf.enforce_q_lims', 0, 'pf.nr.max_it', 50, 'pf.tol', 1e-9);
    [results, ok] = runpf(mpc, opt);
    solution = struct('bus', results.bus, 'gen', results.gen, ...
                      'branch', results.branch, 'baseMVA', results.baseMVA);
    save('-mat7-binary', fullfile(out, [name '-matpower.mat']), 'solution', 'ok');
end

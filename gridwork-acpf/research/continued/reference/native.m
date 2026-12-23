% Solve each literal source at both settings without altering generator rows.
mp_root = getenv('MATPOWER_DIR');
folder = getenv('STUDY_DIR');
addpath(genpath(mp_root));
manifest = jsondecode(fileread(fullfile(folder, 'manifest.json')));
records = {};
for i = 1:numel(manifest)
    item = manifest(i);
    for enforce = [0, 1]
        rec = struct('name', item.name, 'source_sha256', item.source_sha256, ...
            'q_demand_mvar', item.q_demand_mvar, 'order', item.order, ...
            'enforce_q_lims', enforce);
        opt = mpoption('verbose', 0, 'out.all', 0, 'pf.alg', 'NR', ...
            'pf.enforce_q_lims', enforce, 'pf.tol', 1e-10, 'pf.nr.max_it', 50);
        try
            mpc = loadcase(fullfile(folder, [item.name '.m']));
            [out, ok] = runpf(mpc, opt);
            rec.success = logical(ok);
            rec.bus = out.bus(:, [1 2 3 4 8 9]);
            rec.gen = out.gen(:, [1 2 3 4 5 6 8]);
            rec.terminal = out.branch(:, [1 2 14 15 16 17]);
            if ~ok
                rec.reason = 'Native solve returned unsuccessful';
            end
        catch err
            rec.success = false;
            rec.reason = err.message;
        end
        records{end+1} = rec;
    end
end
result = struct('matpower_revision', getenv('MATPOWER_REV'), ...
    'runner_revision', getenv('GITHUB_SHA'), 'workflow_run', getenv('GITHUB_RUN_ID'), ...
    'octave_version', version, 'matpower_version', mpver(), 'base_mva', 100, ...
    'mp_core_available', logical(have_feature('mp_core')), ...
    'legacy_core_option', opt.exp.use_legacy_core, ...
    'algorithm', opt.pf.alg, 'tolerance_pu', opt.pf.tol, 'iteration_cap', opt.pf.nr.max_it);
result.bus_columns = {'source_bus','bus_type','pd_mw','qd_mvar','vm_pu','va_deg'};
result.generator_columns = {'source_bus','pg_mw','qg_mvar','qmax_mvar','qmin_mvar','vg_pu','status'};
result.terminal_columns = {'from_bus','to_bus','p_from_mw','q_from_mvar','p_to_mw','q_to_mvar'};
result.records = records;
fid = fopen(fullfile(folder, 'native.json'), 'w');
assert(fid >= 0);
fprintf(fid, '%s\n', jsonencode(result));
fclose(fid);

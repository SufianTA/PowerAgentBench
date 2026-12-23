% Export literal input matrices once, then run both engines on those snapshots.
root = getenv('MATPOWER_ROOT');
addpath(genpath(root));
out = getenv('TRIAL_OUT');
names = {'case6ww', 'case30Q', 'case2869pegase'};
for j = 1:numel(names)
    name = names{j};
    snapshot = fullfile(out, [name '.mat']);
    if strcmp(getenv('TRIAL_MODE'), 'snapshot')
        mpc = feval(name);
        save('-mat7-binary', snapshot, 'mpc');
        continue;
    end
    load(snapshot, 'mpc');
    modes = [0, 2];
    if j == 3, modes = 0; end
    for mode = modes
        profile = 'basic';
        if mode, profile = 'qlim'; end
        prefix = fullfile(out, [getenv('TRIAL_VERSION') '-' name '-' profile]);
        try
            opt = mpoption('verbose', 0, 'out.all', 0, 'pf.alg', 'NR', ...
                           'pf.tol', 1e-9, 'pf.nr.max_it', 25, 'pf.enforce_q_lims', mode);
            [sol, ok] = runpf(mpc, opt);
            if ~ok, error('Native Newton did not converge'); end
            assert(isequal(sol.bus(:,1), mpc.bus(:,1)));
            assert(isequal(sol.branch(:,[1 2]), mpc.branch(:,[1 2])));
            raw = struct('version', '2', 'baseMVA', mpc.baseMVA, ...
                         'bus', mpc.bus(:,1:13), 'branch', mpc.branch(:,1:13));
            raw.gen = cell(rows(mpc.gen),1);
            for k = 1:rows(mpc.gen)
                row = num2cell(mpc.gen(k,1:10));
                if row{4} == Inf, row{4} = '+inf'; end
                if row{5} == -Inf, row{5} = '-inf'; end
                raw.gen{k} = row;
            end
            [found, ix] = ismember(sol.gen(:,1), sol.bus(:,1));
            assert(all(found));
            online = sol.gen(:,8) > 0;
            totals = zeros(rows(sol.bus), 2);
            for k = find(online)'
                totals(ix(k),:) += sol.gen(k,[2 3]);
            end
            state = struct('converged', true, 'bus_ids', sol.bus(:,1), ...
                'vm_pu', sol.bus(:,8), 'va_deg', sol.bus(:,9), ...
                'generation_by_bus_mva', totals, 'branch_from_mva', sol.branch(:,[14 15]), ...
                'branch_to_mva', sol.branch(:,[16 17]));
            body = struct('case',raw, 'profile',profile, 'solution',state);
            f = fopen([prefix '.json'],'w'); assert(f >= 0);
            fputs(f,jsonencode(body)); fclose(f);
        catch err
            f = fopen([prefix '.error'],'w'); assert(f >= 0);
            fputs(f,err.message); fclose(f);
        end
    end
end

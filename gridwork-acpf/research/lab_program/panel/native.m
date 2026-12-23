% Capture each source struct once; solve each separate native process from that snapshot.
mp_root = getenv('MATPOWER_ROOT');
addpath(genpath(mp_root));
file = getenv('PANEL_INPUT');
if strcmp(getenv('PANEL_MODE'), 'export')
    mpc = feval(getenv('PANEL_CASE'));
    save('-mat7-binary', file, 'mpc');
else
    load(file, 'mpc');
    qmode = 2 * strcmp(getenv('PANEL_PROFILE'), 'qlim');
    opts = mpoption('verbose',0,'out.all',0,'pf.alg','NR','pf.tol',1e-8, ...
                    'pf.nr.max_it',50,'pf.enforce_q_lims',qmode);
    [sol, ok] = runpf(mpc,opts);
    assert(isequal(sol.bus(:,1),mpc.bus(:,1)));
    assert(isequal(sol.branch(:,[1 2]),mpc.branch(:,[1 2])));
    [found, ix] = ismember(sol.gen(:,1),sol.bus(:,1));
    assert(all(found));
    totals = zeros(rows(sol.bus),2);
    for k = find(sol.gen(:,8)>0)'
        totals(ix(k),:) += sol.gen(k,[2 3]);
    end
    r = struct('converged',logical(ok),'bus_ids',sol.bus(:,1),'vm_pu',sol.bus(:,8), ...
        'va_deg',sol.bus(:,9),'generation_by_bus_mva',totals, ...
        'branch_from_mva',sol.branch(:,[14 15]),'branch_to_mva',sol.branch(:,[16 17]));
    % Octave jsonencode flattens a one-row numeric matrix. Force the
    % declared list-of-terminal-pairs schema, including a one-branch circuit.
    r.branch_from_mva = num2cell(sol.branch(:,[14 15]),2);
    r.branch_to_mva = num2cell(sol.branch(:,[16 17]),2);
    if isfield(sol,'iterations'), r.iterations = sol.iterations; end
    r.final_bus_types = sol.bus(:,2);
    r.solved_generator_rows = sol.gen(:,1:3);
    f = fopen(getenv('PANEL_OUTPUT'),'w'); assert(f >= 0);
    fputs(f,jsonencode(r)); fclose(f);
end

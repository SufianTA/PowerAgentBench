% Read the public source arrays and independently solve the published profile.
addpath(genpath(getenv('MATPOWER_DIR')));
define_constants;
rows = jsondecode(fileread(getenv('CASE_INPUTS')));
result = {};
opt = mpoption('verbose', 0, 'out.all', 0, 'pf.alg', 'NR', 'pf.tol', 1e-10, 'pf.nr.max_it', 50, 'pf.enforce_q_lims', 0);
for i = 1:numel(rows)
    entry = rows(i);
    c = entry.network_input;
    mpc = struct('version', '2', 'baseMVA', c.baseMVA, 'bus', c.bus, 'branch', c.branch, 'gen', c.gen);
    mpc.bus(:, VA) = 0;
    mpc.bus(mpc.bus(:, BUS_TYPE) == PQ, VM) = 1;
    mpc.branch(c.outage_rows(:)+1, BR_STATUS) = 0;
    rec = struct('id', entry.id, 'success', false, 'terminals', []);
    try
        [sol, ok] = runpf(mpc, opt);
        rec.success = logical(ok);
        if ok
            line = c.monitor_row+1;
            assert(isequal(sol.branch(line,[F_BUS,T_BUS]), mpc.branch(line,[F_BUS,T_BUS])));
            rec.terminals = sol.branch(line, [PF,QF,PT,QT]);
        end
    catch err
        fprintf(2, 'Native assessment failed on %s: %s\n', entry.id, err.message);
        rec.success = false;
    end
    result{end+1} = rec;
end
fid = fopen(getenv('NATIVE_OUTPUT'), 'w');
assert(fid >= 0);
fputs(fid, jsonencode(result));
fclose(fid);

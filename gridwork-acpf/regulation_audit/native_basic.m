% Product interoperability example only. No constrained-policy comparison.
root = getenv('MATPOWER_ROOT');
addpath(genpath(root));
mpc = case1354pegase();
opt = mpoption('verbose', 0, 'out.all', 0, 'pf.enforce_q_lims', 0);
[sol, ok] = runpf(mpc, opt);
assert(ok);
raw = struct('version', '2', 'baseMVA', mpc.baseMVA, 'bus', mpc.bus(:,1:13), ...
             'branch', mpc.branch(:,1:13));
raw.gen = cell(rows(mpc.gen), 1);
low = 0;
high = 0;
for i = 1:rows(mpc.gen)
    row = num2cell(mpc.gen(i,1:10));
    if row{4} == Inf
        row{4} = '+inf';
        high += 1;
    end
    if row{5} == -Inf
        row{5} = '-inf';
        low += 1;
    end
    raw.gen{i} = row;
end
assert(low + high > 0, 'Example requires explicit infinite Q capability in the source');
totals = zeros(rows(sol.bus),2);
for i = 1:rows(sol.gen)
    if sol.gen(i,8) > 0
        bus = find(sol.bus(:,1) == sol.gen(i,1));
        totals(bus,:) += sol.gen(i,[2 3]);
    end
end
state = struct('converged', true, 'bus_ids', sol.bus(:,1), 'vm_pu', sol.bus(:,8), ...
               'va_deg', sol.bus(:,9), 'generation_by_bus_mva', totals, ...
               'branch_from_mva', sol.branch(:,[14 15]), 'branch_to_mva', sol.branch(:,[16 17]));
request = struct('case', raw, 'solution', state, 'profile', 'basic');
fid = fopen('native-basic.json', 'w');
assert(fid >= 0);
fputs(fid, jsonencode(request));
fclose(fid);
printf('Native MATPOWER basic: %d buses, %d infinite lower and %d infinite upper Q limits\n', ...
       rows(mpc.bus), low, high);

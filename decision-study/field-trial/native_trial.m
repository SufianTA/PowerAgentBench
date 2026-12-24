% Same static AC profile and explicit single connected component as the Python trial.
addpath(genpath(getenv('MATPOWER_DIR')));
define_constants;
inputs = jsondecode(fileread(getenv('CASE_INPUTS')));
opt = mpoption('verbose', 0, 'out.all', 0, 'pf.alg', 'NR', 'pf.tol', 1e-10, 'pf.nr.max_it', 30, 'pf.enforce_q_lims', 0);
results = {};
for i = 1:numel(inputs)
    c = inputs(i).network_input;
    mpc = struct('version', '2', 'baseMVA', c.baseMVA, 'bus', c.bus, 'branch', c.branch, 'gen', c.gen);
    mpc.branch(c.outage_rows(:)+1, BR_STATUS) = 0;
    rec = struct('id',inputs(i).id,'status','unavailable','reason','','terminals',[]);
    try
        active = mpc.branch(mpc.branch(:, BR_STATUS)>0, :);
        reached = mpc.bus(1,BUS_I);
        while true
            near = ismember(active(:,F_BUS),reached) | ismember(active(:,T_BUS),reached);
            following = unique([reached(:); active(near,F_BUS); active(near,T_BUS)]);
            if numel(following)==numel(reached), break; end
            reached=following;
        end
        if numel(reached) ~= size(mpc.bus,1), error('Disconnected source network'); end
        [out, ok] = runpf(mpc,opt);
        assert(ok && all(isfinite(out.bus(:,VM))) && all(isfinite(out.bus(:,VA))));
        idx = c.monitor_row+1;
        assert(isequal(out.branch(idx,[F_BUS,T_BUS]), mpc.branch(idx,[F_BUS,T_BUS])));
        r = out.branch(idx,[PF,QF,PT,QT]);
        assert(all(isfinite(r)));
        rec.status='ok'; rec.terminals=r;
    catch err
        rec.reason=err.message;
    end
    results{end+1} = rec;
end
fid=fopen(getenv('NATIVE_OUTPUT'),'w'); assert(fid>=0);
fputs(fid,jsonencode(results)); fclose(fid);

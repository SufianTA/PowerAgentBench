% One MATPOWER call per condition, preserving its reported control transitions.
addpath(genpath(getenv('MATPOWER_ROOT')));
snapshot = getenv('PANEL_INPUT');
if strcmp(getenv('PANEL_MODE'), 'export')
    mpc = feval(getenv('PANEL_CASE'));
    save('-mat7-binary',snapshot,'mpc');
else
    load(snapshot,'mpc');
    internal = ext2int(mpc);
    qmode = 2 * strcmp(getenv('PANEL_PROFILE'),'qlim');
    options = mpoption('verbose',1,'out.all',0,'pf.alg','NR','pf.tol',1e-8, ...
                       'pf.nr.max_it',50,'pf.enforce_q_lims',qmode);
    text = evalc('[sol,ok] = runpf(mpc,options);');
    dest = getenv('PANEL_OUTPUT');
    fid = fopen([dest '.trace.txt'],'w'); assert(fid >= 0);
    fputs(fid,text); fclose(fid);
    assert(isequal(sol.bus(:,1),mpc.bus(:,1)));
    assert(isequal(sol.branch(:,[1 2]),mpc.branch(:,[1 2])));
    assert(isequal(sol.gen(:,1),mpc.gen(:,1)));
    ids = regexp(text,'Bus ([0-9]+) is new slack bus','tokens');
    rawidx = zeros(numel(ids),1);
    for i=1:numel(ids), rawidx(i) = str2double(ids{i}{1}); end
    refs = internal.order.bus.i2e(rawidx);
    initial = mpc.bus(mpc.bus(:,2)==3,1);
    final = sol.bus(sol.bus(:,2)==3,1);
    if ok && ~isempty(refs), assert(isequal(refs(end),final)); end
    if ok && isempty(refs), assert(isequal(initial,final)); end
    [found,ix]=ismember(sol.gen(:,1),sol.bus(:,1)); assert(all(found));
    totals=zeros(rows(sol.bus),2);
    for i=find(sol.gen(:,8)>0)', totals(ix(i),:) += sol.gen(i,[2 3]); end
    r=struct('converged',logical(ok),'bus_ids',sol.bus(:,1),'vm_pu',sol.bus(:,8), ...
             'va_deg',sol.bus(:,9),'generation_by_bus_mva',totals);
    r.branch_from_mva=num2cell(sol.branch(:,[14 15]),2);
    r.branch_to_mva=num2cell(sol.branch(:,[16 17]),2);
    if isfield(sol,'iterations'), r.iterations=sol.iterations; end
    r.final_bus_types=sol.bus(:,2);
    r.native_trace=struct('initial',{num2cell(initial(:)')},'switches',{num2cell(refs(:)')}, ...
                         'final',{num2cell(final(:)')});
    fid=fopen(dest,'w');assert(fid>=0);fputs(fid,jsonencode(r));fclose(fid);
end

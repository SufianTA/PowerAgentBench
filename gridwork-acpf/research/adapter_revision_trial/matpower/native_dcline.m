% Native independent source model for the DC extension scope check.
% The same original DC declaration is sent for candidates solved with
% the MATPOWER callback enabled and disabled.
addpath(genpath(getenv('MATPOWER_ROOT')));
mpc = t_case9_dcline();
opt = mpoption('verbose',0,'out.all',0,'pf.alg','NR','pf.tol',1e-9);
for enabled = [0, 1]
    study = mpc;
    if enabled, study = toggle_dcline(study, 'on'); end
    [r, ok] = runpf(study,opt);
    assert(ok);
    raw = struct('version','2','baseMVA',mpc.baseMVA,'bus',mpc.bus(:,1:13), ...
                 'gen',mpc.gen(:,1:10),'branch',mpc.branch(:,1:13),'dcline',mpc.dcline(:,1:17));
    [known, index] = ismember(r.gen(:,1),r.bus(:,1));
    assert(all(known));
    totals = zeros(rows(r.bus),2);
    for k = find(r.gen(:,8) > 0)'
        totals(index(k),:) += r.gen(k,[2 3]);
    end
    state = struct('converged',true,'bus_ids',r.bus(:,1),'vm_pu',r.bus(:,8), ...
                   'va_deg',r.bus(:,9),'generation_by_bus_mva',totals, ...
                   'branch_from_mva',r.branch(:,[14 15]),'branch_to_mva',r.branch(:,[16 17]));
    body = struct('case',raw,'profile','basic','solution',state);
    f = fopen(fullfile(getenv('TRIAL_OUT'),sprintf('case9dc-%d.json',enabled)),'w');
    assert(f >= 0); fputs(f,jsonencode(body)); fclose(f);
end

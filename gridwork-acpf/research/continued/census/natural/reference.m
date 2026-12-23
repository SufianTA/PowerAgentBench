% Save the unchanged source before attempting Newton, even if the reference fails.
addpath(genpath(getenv('MATPOWER_ROOT')));
name = getenv('CASE_NAME');
prefix = fullfile(getenv('STUDY_OUT'), name);
try
    mpc = loadcase(fullfile(getenv('PGLIB_DIR'), [name '.m']));
    save('-mat7-binary', [prefix '-source.mat'], 'mpc');
    options = mpoption('verbose',0,'out.all',0,'pf.alg','NR','pf.enforce_q_lims',0,'pf.nr.max_it',50,'pf.tol',1e-9);
    [res, ok] = runpf(mpc, options);
    bus_result = res.bus;
    branch_result = res.branch;
    save('-mat7-binary', [prefix '-ref.mat'], 'bus_result', 'branch_result','ok');
catch err
    fid = fopen([prefix '-reference.error'], 'w');
    fputs(fid, err.message);
    fclose(fid);
end

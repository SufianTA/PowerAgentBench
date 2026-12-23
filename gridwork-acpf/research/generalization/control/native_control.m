% Acquire the single pinned stock case once, then solve independently supplied PF copies.
addpath(getenv('MATPOWER_ROOT'));
install_matpower(1, 0, 0);
location = getenv('CONTROL_TMP');
if strcmp(getenv('CONTROL_MODE'), 'export')
    source = loadcase(fullfile(getenv('MATPOWER_ROOT'), 'data', 'case1888rte.m'));
    mpc = struct('version', '2', 'baseMVA', source.baseMVA, 'bus', source.bus, ...
                 'gen', source.gen, 'branch', source.branch);
    save('-mat7-binary', fullfile(location, 'original.mat'), 'mpc');
else
    names = strsplit(strtrim(fileread(fullfile(location,'arms.txt'))));
    opts = mpoption('verbose',0,'out.all',0,'pf.alg','NR','pf.tol',1e-9, ...
                    'pf.nr.max_it',50,'pf.enforce_q_lims',0);
    for i = 1:numel(names)
        prefix=fullfile(location,names{i});
        load([prefix '.input.mat'],'mpc');
        try
            [r, ok]=runpf(mpc,opts);
            assert(isequal(mpc.bus(:,1), r.bus(:,1)));
            assert(isequal(mpc.branch(:,[1 2 11]), r.branch(:,[1 2 11])));
            assert(isequal(mpc.gen(:,[1 8]), r.gen(:,[1 8])));
            solution=struct('bus',r.bus,'gen',r.gen,'branch',r.branch);
            save('-mat7-binary',[prefix '.native.mat'],'ok','solution');
        catch err
            fid=fopen([prefix '.error'],'w'); assert(fid>=0);
            fprintf(fid,'%s',err.message); fclose(fid);
        end
    end
end


% Native reference and generator row provenance. PF uses only standard numeric matrices.
addpath(genpath(getenv('MATPOWER_ROOT')));
stem = getenv('CASE_NAME');
variant = getenv('REPRESENTATION');
out = getenv('STUDY_OUT');
base = fullfile(out, stem);
try
    if strcmp(variant, 'original')
        mpc = loadcase(fullfile(getenv('PGLIB_ROOT'), [stem '.m']));
        save('-mat7-binary', [base '-original-source.mat'], 'mpc');
    else
        load([base '-original-source.mat'], 'mpc');
        g = mpc.gen;
        bus = NaN;
        row = NaN;
        pv = sort(mpc.bus(mpc.bus(:, 2) == 2, 1));
        for b = pv'
            ids = find(g(:, 1) == b);
            if ~isempty(ids) && all(g(ids, 8) > 0) && all(g(ids, 6) == g(ids(1), 6))
                bus = b;
                row = ids(1);
                break;
            end
        end
        if isnan(row)
            fid = fopen([base '-ineligible'], 'w');
            fputs(fid, 'No qualifying type-2 bus');
            fclose(fid);
            return;
        end
        index = [1:row-1, row, row:size(g,1)];
        mpc.gen = g(index,:);
        mpc.gen(row, 8) = 0;
        if isfield(mpc,'gencost')
            if size(mpc.gencost,1) == size(g,1)
                mpc.gencost = mpc.gencost(index,:);
            elseif size(mpc.gencost,1) == 2*size(g,1)
                mpc.gencost = mpc.gencost([index, index+size(g,1)],:);
            else
                error('Unresolved generator-cost identity');
            end
        end
        keys = {'gentype','genfuel'};
        for j = 1:numel(keys)
            k = keys{j};
            if isfield(mpc,k)
                mpc.(k) = mpc.(k)(index,:);
            end
        end
        save('-mat7-binary',[base '-duplicate-source.mat'],'mpc','bus','row');
    end
    opt = mpoption('verbose',0,'out.all',0,'pf.alg','NR','pf.enforce_q_lims',0,'pf.nr.max_it',50,'pf.tol',1e-9);
    [res, ok] = runpf(mpc, opt);
    bus_result=res.bus;
    branch_result=res.branch;
    save('-mat7-binary',[base '-' variant '-reference.mat'],'bus_result','branch_result','ok');
catch err
    fid=fopen([base '-' variant '-error'],'w');
    fputs(fid,err.message);
    fclose(fid);
end

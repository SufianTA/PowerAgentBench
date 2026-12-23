% Controlled source split and native power-flow reference. Input cases are pinned.
folder = getenv('STUDY_DIR');
root = getenv('MATPOWER_DIR');
addpath(genpath(root));
names = {'case14', 'case57', 'case118', 'case9', 'case30', 'case39'};
variants = {'original', 'small_first', 'large_first'};
for ci = 1:numel(names)
    name = names{ci};
    original = loadcase(fullfile(root, 'data', [name '.m']));
    ids = sort(original.bus(original.bus(:,2) == 2, 1));
    pick = [];
    bus_id = [];
    for id = ids'
        rows = find(original.gen(:,1) == id & original.gen(:,8) > 0);
        if numel(rows) == 1
            g = original.gen(rows,:);
            if ~(g(9) == 0 && g(10) < 0) && isfinite(g(4)) && isfinite(g(5)) && g(4) > g(5)
                pick = rows; bus_id = id; break
            end
        end
    end
    if isempty(pick)
        f = fopen(fullfile(folder, [name '-ineligible.txt']), 'w');
        fprintf(f, 'No eligible online conventional machine on a PV bus'); fclose(f);
        continue
    end
    for vi = 1:numel(variants)
        mpc = original;
        if vi > 1
            n = size(mpc.gen, 1);
            source_index = [1:pick, pick:n];
            mpc.gen = mpc.gen(source_index,:);
            share = [1/8; 7/8];
            if vi == 3
                share = flipud(share);
            end
            cols = [2 3 4 5 7 9 10];
            mpc.gen(pick:pick+1, cols) = share * original.gen(pick,cols);
            if isfield(mpc,'gencost')
                if size(mpc.gencost,1) == 2*n
                    cost_index = [source_index, n+source_index];
                else
                    assert(size(mpc.gencost,1)==n);
                    cost_index = source_index;
                end
                mpc.gencost = mpc.gencost(cost_index,:);
            end
            for k = {'genfuel','gentype'}
                if isfield(mpc,k{1})
                    value = mpc.(k{1}); mpc.(k{1}) = value(source_index,:);
                end
            end
            assert(max(abs(sum(mpc.gen(pick:pick+1,cols),1)-original.gen(pick,cols))) < 1e-10);
        end
        stem = [name '-' variants{vi}];
        save('-mat7-binary', fullfile(folder,[stem '.mat']), 'mpc','bus_id','pick');
        for enforce = [0,1]
            opt=mpoption('verbose',0,'out.all',0,'pf.alg','NR','pf.enforce_q_lims',enforce,'pf.tol',1e-10,'pf.nr.max_it',50);
            rec=struct('status','unavailable');
            try
                [r,ok]=runpf(mpc,opt);
                if ok
                    assert(isequal(mpc.bus(:,1), r.bus(:,1)) && isequal(mpc.branch(:,1:2),r.branch(:,1:2)));
                    assert(isequal(mpc.gen(:,1),r.gen(:,1)) && isequal(mpc.gen(:,8),r.gen(:,8)));
                    rec=struct('status','assessed','bus_ids',r.bus(:,1)','vm_pu',r.bus(:,8)', ...
                        'terminal_mw_mvar',r.branch(:,14:17),'q_mvar',sum(r.gen(r.gen(:,1)==bus_id & r.gen(:,8)>0,3)));
                else
                    rec.reason='Native solve returned unsuccessful';
                end
            catch err
                rec.reason=err.message;
            end
            f=fopen(fullfile(folder,sprintf('%s-%d-native.json',stem,enforce)),'w');
            fprintf(f,'%s\n',jsonencode(rec)); fclose(f);
        end
    end
end

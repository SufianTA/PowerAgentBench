% Re-run the original source and reverse the four existing records at bus 101.
root=getenv('MATPOWER_DIR'); folder=getenv('STUDY_DIR');
addpath(genpath(root));
source=loadcase(fullfile(getenv('PGLIB_DIR'),'pglib_opf_case73_ieee_rts.m'));
rows101=find(source.gen(:,1)==101);
eligible=(numel(rows101)==4 && all(source.gen(rows101,8)>0) ...
    && numel(unique(source.gen(rows101,6)))==1 && source.bus(source.bus(:,1)==101,2)==2);
if ~eligible
    fid=fopen(fullfile(folder,'ineligible.txt'),'w'); fprintf(fid,'Bus 101 lacks four available common-target PV units'); fclose(fid);
    return
end
for reversed=[0,1]
    mpc=source;
    source_rows=(1:size(mpc.gen,1))';
    if reversed
        source_rows(rows101)=flipud(source_rows(rows101));
        mpc.gen=source.gen(source_rows,:);
        if isfield(source,'gencost')
            ng=size(source.gen,1);
            if size(source.gencost,1)==2*ng
                mpc.gencost=source.gencost([source_rows;ng+source_rows],:);
            else
                assert(size(source.gencost,1)==ng);
                mpc.gencost=source.gencost(source_rows,:);
            end
        end
        for field={'genfuel','gentype'}
            if isfield(mpc,field{1})
                x=source.(field{1}); mpc.(field{1})=x(source_rows,:);
            end
        end
    end
    assert(isequal(source.bus,mpc.bus) && isequal(source.branch,mpc.branch));
    assert(isequal(sortrows(mpc.gen(rows101,:)),sortrows(source.gen(rows101,:))));
    save('-mat7-binary',fullfile(folder,sprintf('input-%d.mat',reversed)),'mpc','source_rows');
    for enforce=[0,1]
        opt=mpoption('verbose',0,'out.all',0,'pf.alg','NR','pf.enforce_q_lims',enforce,'pf.tol',1e-10,'pf.nr.max_it',50);
        rec=struct('status','unavailable','stage','solve');
        try
            [r,ok]=runpf(mpc,opt);
            if ~ok
                rec.reason='Native solve returned unsuccessful';
            else
                assert(isequal(mpc.bus(:,1),r.bus(:,1)) && isequal(mpc.branch(:,1:2),r.branch(:,1:2)));
                assert(isequal(mpc.gen(:,1),r.gen(:,1)) && isequal(mpc.gen(:,8),r.gen(:,8)));
                units={};
                for i=rows101'
                    units{end+1}=struct('source_row',source_rows(i),'representation_row',i,'kind','matpower_gen', ...
                        'active',logical(r.gen(i,8)>0),'p_mw',r.gen(i,2),'q_mvar',r.gen(i,3), ...
                        'qmin_mvar',r.gen(i,5),'qmax_mvar',r.gen(i,4));
                end
                rec=struct('status','assessed','bus_ids',r.bus(:,1)','vm_pu',r.bus(:,8)', ...
                    'terminal_mw_mvar',r.branch(:,14:17),'q_mvar',sum(r.gen(rows101,3)));
                rec.units=units;
                rec.all_generator_columns={'source_row','representation_row','bus','pg_mw','qg_mvar','qmax_mvar','qmin_mvar','vg_pu','status'};
                rec.all_generators=[source_rows (1:size(r.gen,1))' r.gen(:,[1 2 3 4 5 6 8])];
                r=struct('bus',r.bus,'branch',r.branch,'gen',r.gen);
                save('-mat7-binary',fullfile(folder,sprintf('%d-%d-native-result.mat',reversed,enforce)),'r','source_rows');
            end
        catch err
            rec=struct('status','unavailable','stage','solve_or_archive','reason',err.message);
        end
        fid=fopen(fullfile(folder,sprintf('%d-%d-native.json',reversed,enforce)),'w');
        fprintf(fid,'%s\n',jsonencode(rec)); fclose(fid);
    end
end

% Evaluate the hash-bound corpus independently through native GNU Octave.
pglib=getenv('PGLIB_DIR'); addpath(pglib); roster=jsondecode(fileread(getenv('ROSTER')));
records={};
for k=1:numel(roster.sources)
    file=roster.sources(k).path; [~,name]=fileparts(file);
    try
        c=feval(name); b=c.bus; g=c.gen; l=c.branch;
        on=g(:,8)>0; act=l(:,11)==1; ref=b(b(:,2)==3,1); ids=b(:,1);
        [from_ok,from]=ismember(l(:,1),ids); [to_ok,to]=ismember(l(:,2),ids);
        assert(all(from_ok) && all(to_ok));
        W=sparse([from(act);to(act)],[to(act);from(act)],1,numel(ids),numel(ids))+speye(numel(ids));
        [~,~,components]=dmperm(W);
        feasible_profile=(numel(ref)==1 && all(ismember(b(:,2),[1,2,3])) && all(b(:,5)>=0) ...
           && all(ismember(l(:,11),[0,1])) && all(l(act,3)>=0) && all(l(act,3).^2+l(act,4).^2>0) ...
           && all(l(act,9)>=0) && numel(components)==2 && numel(unique(ids))==numel(ids));
        rec=struct('path',file,'numeric_profile',logical(feasible_profile),'signed_demand',sum(b(:,3)), ...
            'negative_shunt_buses',sum(b(:,5)<0),'negative_resistance_branches',sum(l(act,3)<0), ...
            'connected_components',numel(components)-1,'n_sources',size(g,1));
        if numel(ref)==1
            units=find(on & g(:,1)==ref);
            rec.ref_bus=ref; rec.reference_count=numel(units);
            rec.numeric_profile=logical(rec.numeric_profile && ~isempty(units) && all(g(units,10)<=g(units,9)));
            if ~isempty(units)
                rec.fixed_nonref=sum(g(on & g(:,1)~=ref,2));
                rec.pmax_all=sum(g(units,9));rec.pmax_first=g(units(1),9);
                rec.held=sum(g(units(2:end),2));rec.first_source_row=units(1);
                rec.all_gap=rec.signed_demand-rec.fixed_nonref-rec.pmax_all;
                rec.first_gap=rec.signed_demand-rec.fixed_nonref-rec.held-rec.pmax_first;
            end
        end
    catch err
        rec=struct('path',file,'error',err.message);
    end
    records{end+1}=rec;
end
fid=fopen(getenv('NATIVE_REPORT'),'w');fprintf(fid,'%s\n',jsonencode(records));fclose(fid);

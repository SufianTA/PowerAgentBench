function cold_trace(v,kind)
    % Observe the first complete AC phasor at the Newton residual / entry.
    base=getenv('RTS_INIT_TRACE');
    if isempty(base) || exist([base '.csv'],'file'), return; end
    stack=dbstack(); names={stack.name};
    if strcmp(kind,'mpcore') && ~any(cellfun(@(s) ~isempty(strfind(s,'nleqs_newton')),names))
        if ~exist([base '.outside'],'file')
            fid=fopen([base '.outside'],'w'); fprintf(fid,'%s\n',names{:}); fclose(fid);
        end
        return;
    end
    dlmwrite([base '.csv'],[real(v(:)),imag(v(:))],'precision','%.17g');
    fid=fopen([base '.kind'],'w'); fprintf(fid,'%s\n',kind,names{:}); fclose(fid);
end

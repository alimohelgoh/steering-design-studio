function T = read_tir(fileName, Tbase)
%READ_TIR  Read Magic Formula coefficients from a Pacejka .tir file.
%
%   T = READ_TIR(fileName)          returns a tyre structure for MF_TYRE_LATERAL
%   T = READ_TIR(fileName, Tbase)   fills coefficients missing from the file
%                                   with those of Tbase
%
%   Lines of the form   KEY = value   $ comment   are parsed; section
%   headers [..] and string values are ignored.  Only the keys used by the
%   pure-side-slip model are required (FNOMIN, UNLOADED_RADIUS, PCY1..PVY4,
%   QBZ1..QHZ4, scaling factors L*).
%
%   Measured .tir files normally use the ISO-W slip sign (PKY1 < 0).  This
%   is detected and flagged (T.ISO_W_SIGN = true) so MF_TYRE_LATERAL maps
%   the outputs to this model's convention.  ALWAYS check the loaded tyre
%   with PLOT_TYRE before trusting the results.

if nargin < 2
    P0 = steering_params();  Tbase = P0.tyreFront;
end
T = Tbase;
fid = fopen(fileName, 'r');
if fid < 0, error('read_tir:open', 'Cannot open %s', fileName); end
cleaner = onCleanup(@() fclose(fid));
while true
    ln = fgetl(fid);
    if ~ischar(ln), break; end
    ln = strtrim(strtok(ln, '$!'));
    if isempty(ln) || ln(1) == '[', continue; end
    tok = regexp(ln, '^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([-+0-9.eEdD]+)\s*$', 'tokens', 'once');
    if isempty(tok), continue; end
    key = upper(tok{1});
    val = str2double(strrep(lower(tok{2}), 'd', 'e'));
    if ~isnan(val), T.(key) = val; end
end
T.name = fileName;
T.ISO_W_SIGN = isfield(T, 'PKY1') && T.PKY1 < 0;
end

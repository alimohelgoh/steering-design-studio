function [T, rmsErr] = fit_tyre_mz(T, data, names)
%FIT_TYRE_MZ  Least-squares fit of Magic Formula aligning-torque coefficients.
%
%   [T, rmsErr] = FIT_TYRE_MZ(T, data, names)
%     T      starting tyre structure (lateral-force coefficients are kept)
%     data   cell array {Fz, [alpha_deg, Mz_Nm]; ...}; Mz positive for
%            positive slip as plotted in the paper (= -Mz of this model)
%     names  coefficients to fit (default QBZ1 QBZ2 QCZ1 QDZ1 QDZ2 QEZ1 QEZ2)
%
%   With no data argument the curves digitised from Fig. 14 of the paper
%   (Continental C16, Fz = 500-1250 N) are used - this is how the default
%   coefficients in STEERING_PARAMS were obtained.

if nargin < 2 || isempty(data), data = paper_fig14(); end
if nargin < 3, names = {'QBZ1','QBZ2','QCZ1','QDZ1','QDZ2','QEZ1','QEZ2'}; end
x0 = cellfun(@(n) T.(n), names);
f  = @(x) cost(x, T, data, names);
opt = optimset('MaxFunEvals', 2e4, 'MaxIter', 2e4, 'TolX', 1e-8, 'TolFun', 1e-8);
x = fminsearch(f, x0, opt);
x = fminsearch(f, x, opt);              % restart to escape simplex collapse
for k = 1:numel(names), T.(names{k}) = x(k); end
nPts = sum(cellfun(@(d) size(d,1), data(:,2)));
rmsErr = sqrt(f(x)/nPts);
end

function e = cost(x, T, data, names)
for k = 1:numel(names), T.(names{k}) = x(k); end
e = 0;
for i = 1:size(data,1)
    a = deg2rad(data{i,2}(:,1));
    [~, Mz] = mf_tyre_lateral(T, a, data{i,1}, 0);
    e = e + sum((-Mz - data{i,2}(:,2)).^2);
end
end

function D = paper_fig14()
% [alpha_deg  Mz_Nm] read from Fig. 14 of Drakulic et al. (2022)
D = { 500, [1 6;  2 11; 3 14; 4 13; 6 9;  8 4.5; 9 3];
      750, [1 12; 2 23; 3 28; 4 27; 6 18; 8 8;   9 5];
     1000, [1 18; 2 35; 3 43; 4 41; 6 27; 8 11;  9 5];
     1250, [1 25; 2 47; 3 56; 4 53; 6 34; 8 10;  9 0]};
end

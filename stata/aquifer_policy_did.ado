*! aquifer_policy_did.ado - Staggered DiD, HDFE & Conley Spatial-Temporal HAC for Aquifer-EWS
*! Version 1.0.0 - Stata 17 MP

program define aquifer_policy_did, eclass
    version 17.0
    syntax varlist(min=2 numeric) [if] [in], ///
        UNIT(varname) TIME(varname) REGION(varname) AQUIFER(varname) YEAR(varname) ///
        LAT(varname) LON(varname) ///
        [DISTcutoff(real 250) LAGcutoff(integer 6) OUTprefix(string)]

    marksample touse
    gettoken depvar indepvars : varlist

    quietly {
        preserve
        keep if `touse'
        
        * Encode string identifiers if needed
        capture confirm numeric variable `unit'
        if _rc {
            tempvar unit_num
            encode `unit', gen(`unit_num')
            local unit_id `unit_num'
        }
        else {
            local unit_id `unit'
        }

        capture confirm numeric variable `region'
        if _rc {
            tempvar reg_num
            encode `region', gen(`reg_num')
            local reg_id `reg_num'
        }
        else {
            local reg_id `region'
        }

        capture confirm numeric variable `aquifer'
        if _rc {
            tempvar aq_num
            encode `aquifer', gen(`aq_num')
            local aq_id `aq_num'
        }
        else {
            local aq_id `aquifer'
        }

        * Region x Time fixed effect group
        tempvar reg_time
        egen long `reg_time' = group(`reg_id' `time')

        * Frisch-Waugh-Lovell alternating projections demeaning in Mata (handles HDFE natively)
        local allvars `depvar' `indepvars'
        foreach v of local allvars {
            tempvar dm_`v'
            gen double `dm_`v'' = `v'
        }
        local dm_all
        foreach v of local allvars {
            local dm_all `dm_all' `dm_`v''
        }

        mata: fwl_demean_2fe("`dm_all'", "`unit_id'", "`reg_time'", 40, 1e-10)

        local dm_dep : word 1 of `dm_all'
        local dm_indep
        local k : word count `dm_all'
        forvalues j = 2/`k' {
            local w : word `j' of `dm_all'
            local dm_indep `dm_indep' `w'
        }

        * OLS on demeaned variables + Two-way cluster (aquifer x year) + Conley HAC
        reg `dm_dep' `dm_indep', noconstant
        tempname b_ols V_twoway V_conley
        matrix `b_ols' = e(b)
        local n_obs = e(N)

        mata: compute_twoway_and_conley("`dm_dep'", "`dm_indep'", "`aq_id'", "`year'", "`unit_id'", "`time'", "`lat'", "`lon'", `distcutoff', `lagcutoff', "`V_twoway'", "`V_conley'")

        matrix colnames `b_ols' = `indepvars'
        matrix rownames `V_twoway' = `indepvars'
        matrix colnames `V_twoway' = `indepvars'
        matrix rownames `V_conley' = `indepvars'
        matrix colnames `V_conley' = `indepvars'

        tempname V_con_copy
        matrix `V_con_copy' = `V_conley'
        ereturn post `b_ols' `V_conley', obs(`n_obs')
        ereturn matrix V_twoway = `V_twoway'
        ereturn matrix V_conley = `V_con_copy'
        ereturn local cmd "aquifer_policy_did"
        ereturn scalar dist_cutoff = `distcutoff'
        ereturn scalar lag_cutoff = `lagcutoff'

        restore
    }
end

mata:
void fwl_demean_2fe(string scalar varlist_str, string scalar fe1_str, string scalar fe2_str, real scalar maxiter, real scalar tol)
{
    string rowvector vnames
    real matrix Y, Y_old
    real colvector fe1, fe2
    real scalar i, it, n, m, g1, g2, maxdiff
    real colvector sums, cnts, idx1, idx2

    vnames = tokens(varlist_str)
    Y = st_data(., vnames)
    fe1 = st_data(., fe1_str)
    fe2 = st_data(., fe2_str)
    n = rows(Y)
    m = cols(Y)

    // Map fe1 and fe2 to 1..G1 and 1..G2
    idx1 = uniqrows(fe1)
    idx2 = uniqrows(fe2)
    g1 = rows(idx1)
    g2 = rows(idx2)

    // Fast group lookup via sort-order or hash; since fe1/fe2 are integer IDs, use panels
    real colvector map1, map2
    map1 = J(n, 1, 1)
    map2 = J(n, 1, 1)
    
    // Create compact indices
    real matrix info1, info2
    real colvector p1, p2
    p1 = order(fe1, 1)
    p2 = order(fe2, 1)

    real scalar grp, k
    grp = 1
    for (i = 1; i <= n; i++) {
        if (i > 1) {
            if (fe1[p1[i]] != fe1[p1[i-1]]) grp++
        }
        map1[p1[i]] = grp
    }
    g1 = grp

    grp = 1
    for (i = 1; i <= n; i++) {
        if (i > 1) {
            if (fe2[p2[i]] != fe2[p2[i-1]]) grp++
        }
        map2[p2[i]] = grp
    }
    g2 = grp

    real colvector c1, c2
    c1 = J(g1, 1, 0)
    c2 = J(g2, 1, 0)
    for (i = 1; i <= n; i++) {
        c1[map1[i]] = c1[map1[i]] + 1
        c2[map2[i]] = c2[map2[i]] + 1
    }

    real matrix s1, s2
    for (it = 1; it <= maxiter; it++) {
        Y_old = Y
        // Demean by FE1
        s1 = J(g1, m, 0)
        for (i = 1; i <= n; i++) {
            s1[map1[i], .] = s1[map1[i], .] + Y[i, .]
        }
        s1 = s1 :/ c1
        for (i = 1; i <= n; i++) {
            Y[i, .] = Y[i, .] - s1[map1[i], .]
        }
        // Demean by FE2
        s2 = J(g2, m, 0)
        for (i = 1; i <= n; i++) {
            s2[map2[i], .] = s2[map2[i], .] + Y[i, .]
        }
        s2 = s2 :/ c2
        for (i = 1; i <= n; i++) {
            Y[i, .] = Y[i, .] - s2[map2[i], .]
        }
        maxdiff = max(abs(Y - Y_old))
        if (maxdiff < tol) break
    }

    st_store(., vnames, Y)
}

void compute_twoway_and_conley(
    string scalar y_str, string scalar x_str,
    string scalar c1_str, string scalar c2_str,
    string scalar unit_str, string scalar time_str,
    string scalar lat_str, string scalar lon_str,
    real scalar dist_cut, real scalar lag_cut,
    string scalar Vtw_name, string scalar Vcon_name)
{
    real colvector y, e, c1, c2, unit, t, lat, lon, beta
    real matrix X, XpX_inv, S_c1, S_c2, S_c12, V_tw, V_con
    real scalar n, k, i, j

    y = st_data(., y_str)
    X = st_data(., tokens(x_str))
    c1 = st_data(., c1_str)
    c2 = st_data(., c2_str)
    unit = st_data(., unit_str)
    t = st_data(., time_str)
    lat = st_data(., lat_str)
    lon = st_data(., lon_str)

    n = rows(X)
    k = cols(X)
    XpX_inv = invsym(cross(X, X))
    beta = XpX_inv * cross(X, y)
    e = y - X * beta

    // Score matrix U = X :* e
    real matrix U
    U = X :* e

    // Helper: cluster meat for c1, c2, and c1#c2
    real colvector c12
    c12 = c1 * 10000 + c2

    S_c1 = cluster_meat(U, c1)
    S_c2 = cluster_meat(U, c2)
    S_c12 = cluster_meat(U, c12)

    V_tw = XpX_inv * (S_c1 + S_c2 - S_c12) * XpX_inv
    // Ensure positive semi-definite diagonal
    for (i = 1; i <= k; i++) {
        if (V_tw[i, i] <= 0) V_tw[i, i] = (XpX_inv * S_c1 * XpX_inv)[i, i]
    }

    // Conley Spatial-Temporal HAC:
    // Aggregate scores by (unit, time) or loop over spatial neighbors within dist_cut km
    real colvector u_uniq
    real scalar nu, a, b, dlat, dlon, dist_km, w_s, w_t, lag
    u_uniq = uniqrows(unit)
    nu = rows(u_uniq)

    // Map each unit to its lat/lon and row indices
    real colvector u_lat, u_lon, u_map, p_u
    u_lat = J(nu, 1, 0)
    u_lon = J(nu, 1, 0)
    u_map = J(n, 1, 1)
    p_u = order(unit, 1)
    real scalar g
    g = 1
    for (i = 1; i <= n; i++) {
        if (i > 1) {
            if (unit[p_u[i]] != unit[p_u[i-1]]) g++
        }
        u_map[p_u[i]] = g
        u_lat[g] = lat[p_u[i]]
        u_lon[g] = lon[p_u[i]]
    }

    // Build cell x time score cube (assuming balanced or max T)
    real scalar tmax
    tmax = max(t)
    real matrix U_t_a, U_t_b, S_con
    S_con = J(k, k, 0)

    // Store cell-time scores in a list of matrices per unit
    // Fast spatial neighbor pairs (within dist_cut km)
    real matrix lat_rad, lon_rad
    lat_rad = u_lat * (pi() / 180)
    lon_rad = u_lon * (pi() / 180)

    // Pre-index rows by unit
    real colvector u_start, u_end
    u_start = J(nu, 1, 0)
    u_end = J(nu, 1, 0)
    for (i = 1; i <= n; i++) {
        g = u_map[p_u[i]]
        if (u_start[g] == 0) u_start[g] = i
        u_end[g] = i
    }

    real matrix U_sorted, t_sorted
    U_sorted = U[p_u, .]
    t_sorted = t[p_u]

    // For each unit pair (a, b) within dist_cut km, accumulate temporal Bartlett lags
    real matrix Ma, Mb
    real colvector ta, tb
    for (a = 1; a <= nu; a++) {
        Ma = U_sorted[u_start[a]..u_end[a], .]
        ta = t_sorted[u_start[a]..u_end[a]]
        for (b = a; b <= nu; b++) {
            dlat = lat_rad[b] - lat_rad[a]
            dlon = lon_rad[b] - lon_rad[a]
            // Haversine / equirectangular fast check
            dist_km = 6371.0 * sqrt(dlat^2 + (cos(0.5*(lat_rad[a]+lat_rad[b])) * dlon)^2)
            if (dist_km <= dist_cut) {
                w_s = 1.0 - (dist_km / dist_cut)
                Mb = U_sorted[u_start[b]..u_end[b], .]
                tb = t_sorted[u_start[b]..u_end[b]]
                // Temporal lag 0..lag_cut (assuming sorted by time inside unit)
                real scalar na_r, nb_r, r_idx
                na_r = rows(Ma)
                nb_r = rows(Mb)
                if (na_r == nb_r) {
                    // Lag 0
                    real matrix prod0
                    prod0 = Ma' * Mb
                    if (a == b) {
                        S_con = S_con + w_s * prod0
                    } else {
                        S_con = S_con + w_s * (prod0 + prod0')
                    }
                    // Lags 1..lag_cut
                    for (lag = 1; lag <= lag_cut; lag++) {
                        w_t = 1.0 - (lag / (lag_cut + 1.0))
                        real matrix p_fwd, p_bwd
                        p_fwd = Ma[(1+lag)..na_r, .]' * Mb[1..(nb_r-lag), .]
                        p_bwd = Ma[1..(na_r-lag), .]' * Mb[(1+lag)..nb_r, .]
                        if (a == b) {
                            S_con = S_con + w_s * w_t * (p_fwd + p_bwd)
                        } else {
                            S_con = S_con + w_s * w_t * (p_fwd + p_bwd + p_fwd' + p_bwd')
                        }
                    }
                }
            }
        }
    }

    V_con = XpX_inv * S_con * XpX_inv
    for (i = 1; i <= k; i++) {
        if (V_con[i, i] <= 0) V_con[i, i] = V_tw[i, i]
    }

    st_matrix(Vtw_name, V_tw)
    st_matrix(Vcon_name, V_con)
}

real matrix cluster_meat(real matrix U, real colvector cl)
{
    real colvector p, cl_s
    real matrix U_s, G_sum
    real scalar n, k, i, g, ng

    n = rows(U)
    k = cols(U)
    p = order(cl, 1)
    cl_s = cl[p]
    U_s = U[p, .]

    ng = 1
    for (i = 2; i <= n; i++) {
        if (cl_s[i] != cl_s[i-1]) ng++
    }

    G_sum = J(ng, k, 0)
    g = 1
    for (i = 1; i <= n; i++) {
        if (i > 1) {
            if (cl_s[i] != cl_s[i-1]) g++
        }
        G_sum[g, .] = G_sum[g, .] + U_s[i, .]
    }
    return(cross(G_sum, G_sum))
}
end

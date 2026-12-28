#!/bin/sh
# SPDX-License-Identifier: MIT
# Glacier only. Run from sky_probe.py --prepare's fresh inputs directory.
# Preserve stdout (version and per-case statuses) and each case's log and MS.
set -u
wsclean -version || exit 1
for name in mlo mhi plain gauss gaussunit cuts outer inner both edge edgecos onlyedgecos nomax nomin overlap nonint edgesub gausssub r0 r1 r3 r4 rs rg rc sep mf join off end gap sub clip br bcut last yy switch pair pairmf joint rowbr fullone fullcube trimone trimcube
do
    if [ ! -d "$name/x.ms" ] || [ -e "$name/log" ]; then
        echo "Expected a fresh fixture in $name" >&2
        exit 1
    fi
done

(cd mlo && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -minuvw-m 5 -maxuvw-m 13 x.ms >log 2>&1)
printf '%s\t%s\n' mlo "$?"
(cd mhi && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -minuvw-m 13 -maxuvw-m 17 x.ms >log 2>&1)
printf '%s\t%s\n' mhi "$?"
(cd plain && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44  x.ms >log 2>&1)
printf '%s\t%s\n' plain "$?"
(cd gauss && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -taper-gaussian 300 x.ms >log 2>&1)
printf '%s\t%s\n' gauss "$?"
(cd gaussunit && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -taper-gaussian 5amin x.ms >log 2>&1)
printf '%s\t%s\n' gaussunit "$?"
(cd cuts && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -minuv-l 160 -maxuv-l 640 x.ms >log 2>&1)
printf '%s\t%s\n' cuts "$?"
(cd outer && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -maxuv-l 640 -taper-tukey 128 x.ms >log 2>&1)
printf '%s\t%s\n' outer "$?"
(cd inner && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -minuv-l 160 -taper-inner-tukey 128 x.ms >log 2>&1)
printf '%s\t%s\n' inner "$?"
(cd both && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -minuv-l 160 -taper-inner-tukey 128 -maxuv-l 640 -taper-tukey 128 -taper-gaussian 300 x.ms >log 2>&1)
printf '%s\t%s\n' both "$?"
(cd edge && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -taper-edge 64 x.ms >log 2>&1)
printf '%s\t%s\n' edge "$?"
(cd edgecos && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -taper-edge 64 -taper-edge-tukey 128 x.ms >log 2>&1)
printf '%s\t%s\n' edgecos "$?"
(cd onlyedgecos && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -taper-edge-tukey 128 x.ms >log 2>&1)
printf '%s\t%s\n' onlyedgecos "$?"
(cd nomax && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -taper-tukey 128 x.ms >log 2>&1)
printf '%s\t%s\n' nomax "$?"
(cd nomin && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -taper-inner-tukey 128 x.ms >log 2>&1)
printf '%s\t%s\n' nomin "$?"
(cd overlap && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -minuv-l 160 -maxuv-l 480 -taper-inner-tukey 320 -taper-tukey 320 x.ms >log 2>&1)
printf '%s\t%s\n' overlap "$?"
(cd nonint && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -taper-edge 75 x.ms >log 2>&1)
printf '%s\t%s\n' nonint "$?"
(cd edgesub && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -super-weight 2 -taper-edge 64 -taper-edge-tukey 128 x.ms >log 2>&1)
printf '%s\t%s\n' edgesub "$?"
(cd gausssub && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight natural -channels-out 44 -super-weight 2 -taper-gaussian 300 x.ms >log 2>&1)
printf '%s\t%s\n' gausssub "$?"
(cd r0 && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -weighting-rank-filter 0 x.ms >log 2>&1)
printf '%s\t%s\n' r0 "$?"
(cd r1 && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -weighting-rank-filter 1 x.ms >log 2>&1)
printf '%s\t%s\n' r1 "$?"
(cd r3 && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform  x.ms >log 2>&1)
printf '%s\t%s\n' r3 "$?"
(cd r4 && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -weighting-rank-filter 1 -weighting-rank-filter-size 4 x.ms >log 2>&1)
printf '%s\t%s\n' r4 "$?"
(cd rs && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -super-weight 2 -weighting-rank-filter 0 x.ms >log 2>&1)
printf '%s\t%s\n' rs "$?"
(cd rg && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -weighting-rank-filter 1 -taper-gaussian 1500 x.ms >log 2>&1)
printf '%s\t%s\n' rg "$?"
(cd rc && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -weighting-rank-filter 1 -maxuv-l 96 x.ms >log 2>&1)
printf '%s\t%s\n' rc "$?"
(cd sep && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -channels-out 4  x.ms >log 2>&1)
printf '%s\t%s\n' sep "$?"
(cd mf && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -channels-out 4 -mf-weighting x.ms >log 2>&1)
printf '%s\t%s\n' mf "$?"
(cd join && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -channels-out 4 -join-channels x.ms >log 2>&1)
printf '%s\t%s\n' join "$?"
(cd off && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -channels-out 4 -join-channels -no-mf-weighting x.ms >log 2>&1)
printf '%s\t%s\n' off "$?"
(cd end && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -channels-out 4 -mf-weighting x.ms >log 2>&1)
printf '%s\t%s\n' end "$?"
(cd gap && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -channels-out 4 -mf-weighting x.ms >log 2>&1)
printf '%s\t%s\n' gap "$?"
(cd sub && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -channels-out 3 -channel-range 0 3 -mf-weighting x.ms >log 2>&1)
printf '%s\t%s\n' sub "$?"
(cd clip && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -channels-out 4 -minuvw-m 90 -maxuvw-m 100 x.ms >log 2>&1)
printf '%s\t%s\n' clip "$?"
(cd br && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight briggs 0.5 -channels-out 4 -mf-weighting x.ms >log 2>&1)
printf '%s\t%s\n' br "$?"
(cd bcut && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight briggs 0.5 -channels-out 4 -mf-weighting -maxuv-l 400 x.ms >log 2>&1)
printf '%s\t%s\n' bcut "$?"
(cd last && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -channels-out 4 -mf-weighting -no-mf-weighting x.ms >log 2>&1)
printf '%s\t%s\n' last "$?"
(cd yy && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol YY -no-update-model-required -weight uniform -channels-out 4 -mf-weighting x.ms >log 2>&1)
printf '%s\t%s\n' yy "$?"
(cd switch && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -channels-out 4 -no-mf-weighting -join-channels x.ms >log 2>&1)
printf '%s\t%s\n' switch "$?"
(cd pair && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -channels-out 2  x.ms >log 2>&1)
printf '%s\t%s\n' pair "$?"
(cd pairmf && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -channels-out 2 -mf-weighting x.ms >log 2>&1)
printf '%s\t%s\n' pairmf "$?"
(cd joint && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight uniform -channels-out 1 -mf-weighting x.ms >log 2>&1)
printf '%s\t%s\n' joint "$?"
(cd rowbr && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight briggs 0.5 -channels-out 4 -minuvw-m 90 -maxuvw-m 100 x.ms >log 2>&1)
printf '%s\t%s\n' rowbr "$?"
(cd fullone && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight briggs 0.5 -channels-out 1 -channel-range 0 4 -mf-weighting -maxuv-l 400 x.ms >log 2>&1)
printf '%s\t%s\n' fullone "$?"
(cd fullcube && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight briggs 0.5 -channels-out 4 -channel-range 0 4 -mf-weighting -maxuv-l 400 x.ms >log 2>&1)
printf '%s\t%s\n' fullcube "$?"
(cd trimone && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight briggs 0.5 -channels-out 1 -channel-range 0 3 -mf-weighting -maxuv-l 400 x.ms >log 2>&1)
printf '%s\t%s\n' trimone "$?"
(cd trimcube && wsclean -gridder wgridder -no-min-grid-resolution -make-psf -save-weights -store-imaging-weights -name w -size 64 64 -padding 1 -scale 0.027976454840372228deg -j 1 -niter 0 -data-column DATA -field 0 -pol I -no-update-model-required -weight briggs 0.5 -channels-out 3 -channel-range 0 3 -mf-weighting -maxuv-l 400 x.ms >log 2>&1)
printf '%s\t%s\n' trimcube "$?"

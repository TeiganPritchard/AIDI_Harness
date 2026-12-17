# A4 expanded development experiments

Nested chronological CV; April–June outer predictions.
Scores are development estimates, including selection across many candidates; not fresh holdout evidence.

Raw best: `forest--all6`. Simplicity recommendation: `boosting--size-type`.
Tolerance: 0.005 absolute mean Brier. Final model selection pending.

| Candidate | Inputs | Mean Brier | Apr | May | Jun | AUC | F1 at 0.50 | Similar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| forest--all6 | 6 | 0.195396 | 0.196273 | 0.190372 | 0.199544 | 0.7656 | 0.7289 | yes |
| forest--without-bldgclass | 5 | 0.195766 | 0.197177 | 0.190441 | 0.199678 | 0.7653 | 0.7262 | yes |
| forest--without-building_age | 5 | 0.195806 | 0.197898 | 0.190542 | 0.198977 | 0.7645 | 0.7214 | yes |
| boosting--without-unitsres | 5 | 0.195829 | 0.192768 | 0.192543 | 0.202176 | 0.7659 | 0.7213 | yes |
| boosting--all6 | 6 | 0.195880 | 0.193480 | 0.193111 | 0.201048 | 0.7652 | 0.7205 | yes |
| boosting--without-building_age | 5 | 0.195949 | 0.192350 | 0.194301 | 0.201195 | 0.7645 | 0.7217 | yes |
| forest--size-type-zip | 4 | 0.196140 | 0.197803 | 0.190909 | 0.199708 | 0.7635 | 0.7246 | yes |
| boosting--without-zipcode | 5 | 0.196149 | 0.195725 | 0.190400 | 0.202320 | 0.7648 | 0.7264 | yes |
| forest--without-unitsres | 5 | 0.196164 | 0.197779 | 0.190430 | 0.200282 | 0.7644 | 0.7242 | yes |
| boosting--without-bldgclass | 5 | 0.196294 | 0.194986 | 0.193609 | 0.200286 | 0.7645 | 0.7188 | yes |
| boosting--size-type-zip | 4 | 0.196312 | 0.192554 | 0.193440 | 0.202942 | 0.7647 | 0.7197 | yes |
| boosting--size-type | 3 | 0.196920 | 0.195843 | 0.191683 | 0.203234 | 0.7633 | 0.7273 | yes |
| forest--original-fixed | 6 | 0.197307 | 0.198884 | 0.193139 | 0.199898 | 0.7660 | 0.7295 | yes |
| forest--size-type | 3 | 0.197546 | 0.198509 | 0.192416 | 0.201712 | 0.7607 | 0.7195 | yes |
| forest--without-zipcode | 5 | 0.198342 | 0.204237 | 0.191137 | 0.199652 | 0.7583 | 0.7200 | yes |
| forest--without-lotarea | 5 | 0.198599 | 0.197573 | 0.195149 | 0.203076 | 0.7573 | 0.7121 | yes |
| extra_trees--without-zipcode | 5 | 0.199714 | 0.205148 | 0.195415 | 0.198579 | 0.7572 | 0.7306 | yes |
| forest--floor-type-zip | 3 | 0.199831 | 0.197155 | 0.197742 | 0.204597 | 0.7552 | 0.7139 | yes |
| boosting--without-lotarea | 5 | 0.200155 | 0.196246 | 0.198220 | 0.205998 | 0.7550 | 0.7176 | yes |
| boosting--floor-type-zip | 3 | 0.200852 | 0.196696 | 0.199203 | 0.206657 | 0.7527 | 0.7188 |  |
| boosting--floor-type | 2 | 0.201193 | 0.197501 | 0.199773 | 0.206305 | 0.7526 | 0.7192 |  |
| forest--floor-type | 2 | 0.201583 | 0.197960 | 0.200736 | 0.206054 | 0.7495 | 0.7086 |  |
| extra_trees--all6 | 6 | 0.201827 | 0.206396 | 0.201143 | 0.197942 | 0.7494 | 0.7240 |  |
| extra_trees--without-unitsres | 5 | 0.202309 | 0.206907 | 0.201914 | 0.198105 | 0.7477 | 0.7246 |  |
| extra_trees--size-type | 3 | 0.203044 | 0.207515 | 0.198531 | 0.203086 | 0.7465 | 0.7244 |  |
| forest--without-bldgarea | 5 | 0.204864 | 0.210649 | 0.200319 | 0.203623 | 0.7379 | 0.7203 |  |
| extra_trees--without-building_age | 5 | 0.205191 | 0.208563 | 0.205361 | 0.201650 | 0.7370 | 0.7189 |  |
| extra_trees--size-type-zip | 4 | 0.205624 | 0.208570 | 0.204596 | 0.203705 | 0.7350 | 0.7196 |  |
| logistic-log--size-type | 3 | 0.205808 | 0.207873 | 0.202730 | 0.206822 | 0.7386 | 0.7177 |  |
| extra_trees--without-lotarea | 5 | 0.206070 | 0.210040 | 0.206177 | 0.201994 | 0.7334 | 0.7185 |  |
| tree--floor-type | 2 | 0.206280 | 0.201383 | 0.204749 | 0.212707 | 0.7311 | 0.7137 |  |
| tree--without-lotarea | 5 | 0.206889 | 0.201578 | 0.205188 | 0.213900 | 0.7276 | 0.7119 |  |
| tree--floor-type-zip | 3 | 0.206889 | 0.201578 | 0.205188 | 0.213900 | 0.7276 | 0.7119 |  |
| boosting--without-bldgarea | 5 | 0.207079 | 0.205882 | 0.207999 | 0.207356 | 0.7349 | 0.7242 |  |
| logistic-log--all6 | 6 | 0.207212 | 0.207832 | 0.207629 | 0.206176 | 0.7334 | 0.7172 |  |
| extra_trees--without-bldgclass | 5 | 0.207979 | 0.213224 | 0.203523 | 0.207190 | 0.7368 | 0.7112 |  |
| extra_trees--without-bldgarea | 5 | 0.208454 | 0.212117 | 0.208020 | 0.205225 | 0.7263 | 0.7169 |  |
| extra_trees--floor-type | 2 | 0.209056 | 0.210188 | 0.207205 | 0.209775 | 0.7324 | 0.7201 |  |
| logistic-log--size-type-zip | 4 | 0.209655 | 0.209738 | 0.210855 | 0.208372 | 0.7262 | 0.7142 |  |
| extra_trees--floor-type-zip | 3 | 0.209861 | 0.210674 | 0.211781 | 0.207128 | 0.7175 | 0.7099 |  |
| tree--without-building_age | 5 | 0.211042 | 0.208624 | 0.204180 | 0.220321 | 0.7238 | 0.6977 |  |
| tree--size-type-zip | 4 | 0.211042 | 0.208624 | 0.204180 | 0.220321 | 0.7238 | 0.6977 |  |
| tree--size-type | 3 | 0.211042 | 0.208624 | 0.204180 | 0.220321 | 0.7238 | 0.6977 |  |
| tree--all6 | 6 | 0.211144 | 0.208624 | 0.204153 | 0.220655 | 0.7235 | 0.6977 |  |
| tree--without-unitsres | 5 | 0.211144 | 0.208624 | 0.204153 | 0.220655 | 0.7235 | 0.6977 |  |
| tree--without-zipcode | 5 | 0.211144 | 0.208624 | 0.204153 | 0.220655 | 0.7235 | 0.6977 |  |
| tree--without-bldgclass | 5 | 0.211144 | 0.208624 | 0.204153 | 0.220655 | 0.7235 | 0.6977 |  |
| tree--without-bldgarea | 5 | 0.212281 | 0.217426 | 0.206847 | 0.212570 | 0.7201 | 0.7132 |  |
| logistic--without-zipcode | 5 | 0.216574 | 0.214969 | 0.216804 | 0.217948 | 0.7071 | 0.7031 |  |
| forest--type-zip | 2 | 0.219564 | 0.222687 | 0.220466 | 0.215540 | 0.6817 | 0.6712 |  |
| logistic--without-lotarea | 5 | 0.219652 | 0.216877 | 0.220696 | 0.221384 | 0.6918 | 0.6934 |  |
| logistic--all6 | 6 | 0.219674 | 0.216889 | 0.220695 | 0.221438 | 0.6917 | 0.6934 |  |
| logistic--without-bldgarea | 5 | 0.219675 | 0.216874 | 0.220675 | 0.221476 | 0.6917 | 0.6934 |  |
| logistic--without-unitsres | 5 | 0.219680 | 0.216877 | 0.220725 | 0.221437 | 0.6917 | 0.6928 |  |
| logistic--type-only | 1 | 0.220763 | 0.220570 | 0.221830 | 0.219889 | 0.6765 | 0.6606 |  |
| logistic--floor-type | 2 | 0.220800 | 0.220311 | 0.221707 | 0.220382 | 0.6854 | 0.6606 |  |
| logistic--size-type | 3 | 0.220851 | 0.220239 | 0.221995 | 0.220320 | 0.6840 | 0.6606 |  |
| extra_trees--type-only | 1 | 0.221020 | 0.220725 | 0.222161 | 0.220173 | 0.6759 | 0.6603 |  |
| boosting--type-only | 1 | 0.221418 | 0.221171 | 0.222114 | 0.220969 | 0.6745 | 0.7066 |  |
| forest--type-only | 1 | 0.221652 | 0.221468 | 0.223395 | 0.220093 | 0.6741 | 0.6705 |  |
| extra_trees--type-zip | 2 | 0.222001 | 0.222689 | 0.226812 | 0.216502 | 0.6736 | 0.6453 |  |
| boosting--type-zip | 2 | 0.222590 | 0.220864 | 0.224968 | 0.221938 | 0.6758 | 0.7269 |  |
| logistic--type-zip | 2 | 0.222932 | 0.220837 | 0.224806 | 0.223153 | 0.6745 | 0.6783 |  |
| logistic--floor-type-zip | 3 | 0.222989 | 0.220525 | 0.224765 | 0.223676 | 0.6744 | 0.6772 |  |
| logistic--size-type-zip | 4 | 0.223000 | 0.220541 | 0.224764 | 0.223697 | 0.6744 | 0.6783 |  |
| logistic--without-building_age | 5 | 0.223002 | 0.220531 | 0.224783 | 0.223692 | 0.6743 | 0.6772 |  |
| tree--type-only | 1 | 0.224284 | 0.222601 | 0.228296 | 0.221953 | 0.6598 | 0.6588 |  |
| tree--type-zip | 2 | 0.224635 | 0.222601 | 0.228418 | 0.222887 | 0.6579 | 0.6322 |  |
| logistic--without-bldgclass | 5 | 0.243087 | 0.241368 | 0.242330 | 0.245562 | 0.5552 | 0.6382 |  |
| prior | 6 | 0.247689 | 0.247722 | 0.247681 | 0.247662 | 0.4989 | 0.7099 |  |

Threshold curves use pooled outer predictions and are descriptive, not threshold-selection proof.
Each outer fold's diagnostic threshold was selected using inner predictions only.
Hyperparameters and thresholds reuse inner folds, so inner scores are selection evidence, not unbiased estimates.
Source-feature counts are distinct raw inputs, not one-hot column counts; the prior consumes no property inputs.
Rolling-window checks are sensitivity analysis of the shortlisted candidates, not an independent test set.

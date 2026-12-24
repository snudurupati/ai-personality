# Control file for condition B.
#
# Condition B is "no personality". This file is deliberately empty of
# behavioral instructions: the runner strips comments, so the B system
# prompt is just the base role line ("You are a thoughtful reading
# companion talking with one long-time member of a book club."), identical
# to condition A minus the personality file.
#
# Why a file at all instead of nothing: both conditions then take the same
# code path (base role + file content), and the only difference between A
# and B is the personality text. If you want a stronger control, replace
# this file with neutral filler of roughly the same length as your
# Personality.md (an about-me paragraph with no behavioral rules) so the
# prompt lengths stay comparable.
#
# Keep this file comment-only unless you are deliberately running the
# neutral-filler control.

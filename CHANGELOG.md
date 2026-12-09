# Changelog

## v1.0.4
- The blade no longer lights up while the saber is put away and the character plays an idle animation (night, cold, hot, desert, high place, waiting, map, waving, sitting...). The animation templates now list as blade off: Kliff's and Oongka's own idle variants (cd_kliff_basic_00 / cd_oongka_basic_00) for one- and two-handed sabers, and Damiane's put-away moves (cd_damian_basic_00: idles, relaxed walking, ship wheel...) for rapier sabers; the Female Kliff version gets both sets. The old put-away filter skipped every "damian" move because its attack filter matched "dam".
- Sabers built with older versions keep the old behaviour. To get the fix, build the saber again with v1.0.4 and uninstall the old saber's mod.

## v1.0.3
- The blade no longer stays lit on the hip or back: Kliff's and Oongka's one- and two-handed sabers list the put-away (sheathed) idle and walk moves as blade off, so the blade is lit only while drawn (new animset_1h / animset_2h templates).
- Damiane's rapier sabers: draw and sheathe slide at the right time again, the blade is off on her hip and stays lit while she blocks (new animset_rapier template: blade on by default, plus off rows for every other weapon's draw and sheathe clip).
- New "Female Kliff version" option (recipe key `female_kliff`, one- and two-handed only) for mods that put Kliff on Damiane's body and moves, such as Heroine of Pywel or Combat Evolved - Female CC. The saber uses her side of the files and matchingtable_phw.xml with its own frozen animset (animset_female.xml). Thanks to 126ddd for the recipe. Sabers without the option build exactly as before.
- The app shows its version (title bar, bottom bar, `--version`, exe file properties).
- Sabers built with older versions keep the old behaviour. To get the fixes, build the saber again with v1.0.3 and uninstall the old saber's mod.

## v1.0.2
- The blade now stays out through every move while the saber is drawn: blocking, parrying, attack ends, Oongka's dual-wield heavy attacks, and Damiane's two-handed and rapier moves. The saber animation now defaults to "blade on"; only drawing (slide out) and sheathing (slide in) are listed.
- Damiane now gets a blade with two-handed sabers.
- Grip 1 and Grip 2 can be flipped end over end and rotated around the hilt axis in 15 degree steps (Flip / Rotate next to the grip rows; recipe keys grip_flip, grip_rot, grip2_flip, grip2_rot). Sabers without them build exactly as before.
- The window fits small screens and 150% display scaling (the left column scrolls, the Build Mod bar stays visible).
- Sabers built with v1.0 / v1.0.1 keep the old behaviour. To get the fix, build the saber again with v1.0.2 and uninstall the old saber's mod.

## v1.0.1
- Release package without archives inside (part meshes as .mesh files, base_library unpacked).

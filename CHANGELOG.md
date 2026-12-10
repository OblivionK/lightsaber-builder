# Changelog

## v1.0.4
- For Crimson Desert 2.07 (the December 10 update) with DMM 5.6.0 or newer.
- Lightsaber sounds built in: every saber ignites, hums, swings and retracts like a lightsaber, for Kliff, Oongka (two-handed and dual-wield heavy attacks too) and Damiane's rapier attacks. Normal swords keep their own sounds. No DLC needed. The sounds are CC0 (public domain) from freesound.org; the authors are listed in "Saber Sounds CREDITS.txt" in each saber's mod. Each saber's mod is now about 59 MB because it carries the sound files. They conflict with other mods that change the same weapon sound banks (sound/windows/*.bnk in group 0004).
- No more blade lighting up on the hip or back while dodging or gliding with the saber put away. The blade also stays lit when you dodge with it drawn.
- No more blade lighting up on the hip or back while punching, kicking or grabbing without a weapon (Kliff, Oongka, Damiane, Female Kliff). Damiane's kicks keep the blade lit, because her rapier combos use them.
- No more blade lighting up during idle animations. When the saber is put away and the character plays an idle (night, cold, hot, desert, high place, waiting, looking at the map, waving, sitting...), the blade now stays off. Fixed for Kliff's and Oongka's one- and two-handed sabers, Damiane's rapier sabers (also her other put-away moves, like relaxed walking and the ship wheel) and the Female Kliff version.
- Engine: the saber's material_key / material_match_info = "flail" (base game, used by no other item); data/sounds = saber Wwise banks: flail branch of the weapon material switches = saber sounds, attack events wrapped in a material switch (saber -> saber swing, anything else -> the original). animset_1h/2h list sheathed dodge/glide clips as blade off.
- Sabers built with older versions keep the old behaviour. To get the fixes, build the saber again with v1.0.4 and uninstall the old saber's mod.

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

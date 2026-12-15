This file gives an overview of the system by the author. More detailed information may be found in the readme_ai.md created by AI that assisted with this code. 

This archiver is meant to replace the old archivers built into each subsystem, reducing the redundancy and volume of data saved. This new archiver saves data by each subsystem. 

# Running the Archiver
The archiver can be run by running the run.py file. Use this format for running the archiver, changing the arguments depending on which subsystem you're targeting and which action you want to take: python run.py {cryo,microwave,magnet,ssrf,all} {start,stop,status}. For example, this command starts all archivers: "python run.py all start". There additinal optional arguments like --data-root PATH/WANTED/TO/SAVE for saving the data to other locations. 

# Configuring the archiver
Each subsystem archiver has a settings.yaml and a pvs.yaml file that configures the archiver. Adding or removing pvs from pvs.yaml changes what is saved by that archiver. settings.yaml is used more for epics configuration and device specific logic. For ssrf, this is where the burn log chooses what to save and for cryo this includes configuration for possible future magnet fill logic where the archiver could read a process variable for whether a magnet fill is occurring and speed up recording based on that.

# Using the archiver
Running the archiver will automatically launch the gui. From the gui, previous data can be inspected from each subsystem including previous burn waveforms. In the GUI, you can also change the save rate for each archiver which is exposed as a pv by each archiver. The data currently saves in csv format, which I chose for smaller file sizes and the simplicity of the data saved here. I have checked to make sure missing pvs won't break this format as well. The exception is the burn log which saves in jsonl format because this archivers saves the whole burn waveform. The data saves to the Genesis data folder by default (`$GENESIS_DATA_ROOT`, else `~/UNH-Genesis-Control-local_data/` on the DAQ), one folder per subsystem; `--data-root` overrides it. (It used to save to /home/shared/cooldown_data; changed 2026-12-08 so it sits with the rest of the Genesis data.) 

If every PV in the current settings is saving every second, then resulting amount of data saved will be ~93 MB per day. I recommend setting each archiver to only save once a minute by default and increase the save rate when needed. 

# Recommendations for integration

This archiver runs on its own, but hasn't been integrated into the genesis startup. All other current archivers need to be disabled and replaced by this one. I recommend changing each start up script to start these archivers as well instead of making these commands separate. The tests related to archiving will also have to be modified. I don't expect there to be many problems with integrating this, but I will share the few problems I have had. I tested the archiver on the simulation which requires different epics addresses (same pv names though) in the settings for each archiver. I changed them back to the default addresses, but those may need to change. I also needed to reconfigure phoebus to read the archiver pvs which probably was a result of that same address change. This reconfiguration used a script for starting the GUI, this script may then not be necessary anymore. 

The ssrf burn log is currently using the burn generation scripts in the genesis code right now, but as you know this will change in the future and will need to be updated. 

I would also recommend checking which pvs are saved and adding/removing them as you see fit. 

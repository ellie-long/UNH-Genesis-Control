<?xml version='1.0' encoding='utf-8'?>
<databrowser>
  <title>Power Supply V/I Readbacks</title>
  <show_toolbar>true</show_toolbar>
  <show_legend>true</show_legend>
  <grid>true</grid>
  <update_period>2.0</update_period>
  <scroll_step>5</scroll_step>
  <scroll>true</scroll>
  <start>-10 minutes</start>
  <end>now</end>
  <archive_rescale>STAGGER</archive_rescale>
  <axes>
    <axis>
      <visible>true</visible>
      <name>Voltage (V)</name>
      <use_axis_name>false</use_axis_name>
      <use_trace_names>true</use_trace_names>
      <right>false</right>
      <color>
        <red>0</red>
        <green>0</green>
        <blue>0</blue>
      </color>
      <autoscale>true</autoscale>
      <log_scale>false</log_scale>
      <grid>true</grid>
    </axis>
    <axis>
      <visible>true</visible>
      <name>Current (A)</name>
      <use_axis_name>false</use_axis_name>
      <use_trace_names>true</use_trace_names>
      <right>true</right>
      <color>
        <red>0</red>
        <green>0</green>
        <blue>0</blue>
      </color>
      <autoscale>true</autoscale>
      <log_scale>false</log_scale>
      <grid>true</grid>
    </axis>
  </axes>
  <annotations />
  <pvlist>
    <pv>
      <display_name>Voltage readback (V)</display_name>
      <visible>true</visible>
      <name>pva://UNH:GEN:MW:PS:VMEAS</name>
      <axis>0</axis>
      <color>
        <red>0</red>
        <green>114</green>
        <blue>178</blue>
      </color>
      <trace_type>LINES_DIRECT</trace_type>
      <linewidth>2</linewidth>
      <line_style>SOLID</line_style>
      <point_type>NONE</point_type>
      <point_size>2</point_size>
      <waveform_index>0</waveform_index>
      <period>0.0</period>
      <ring_size>5000</ring_size>
      <request>OPTIMIZED</request>
    </pv>
    <pv>
      <display_name>Current readback (A)</display_name>
      <visible>true</visible>
      <name>pva://UNH:GEN:MW:PS:IMEAS</name>
      <axis>1</axis>
      <color>
        <red>230</red>
        <green>159</green>
        <blue>0</blue>
      </color>
      <trace_type>LINES_DIRECT</trace_type>
      <linewidth>2</linewidth>
      <line_style>SOLID</line_style>
      <point_type>NONE</point_type>
      <point_size>2</point_size>
      <waveform_index>0</waveform_index>
      <period>0.0</period>
      <ring_size>5000</ring_size>
      <request>OPTIMIZED</request>
    </pv>
  </pvlist>
</databrowser>
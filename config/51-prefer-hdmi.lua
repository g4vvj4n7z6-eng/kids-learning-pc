-- WirePlumber 0.4: prefer any HDMI output as the default sound device whenever a TV with audio is connected.
table.insert(alsa_monitor.rules, {
  matches = { { { "node.name", "matches", "alsa_output.*hdmi*" } } },
  apply_properties = { ["priority.session"] = 2000, ["priority.driver"] = 2000 },
})

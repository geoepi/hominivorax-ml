# Assign canonical centroids using the same state polygon layer as the W50 maps.
args <- commandArgs(trailingOnly = TRUE)
suppressPackageStartupMessages(library(sf))
states <- st_as_sf(read.csv(args[[1]]), wkt = "geometry_wkt", crs = 4326)
austin <- st_sfc(st_point(c(-97.7431, 30.2672)), crs = 4326)
texas <- states[st_intersects(austin, states)[[1]], ]
stopifnot(nrow(texas) == 1, st_bbox(texas)[["xmin"]] < -105)
nodes <- st_as_sf(read.csv(args[[2]]), coords = c("lon", "lat"), crs = 4326)
inside <- lengths(st_intersects(nodes, texas)) > 0
write.csv(st_drop_geometry(nodes[inside, "model_node_id"]), args[[3]], row.names = FALSE)

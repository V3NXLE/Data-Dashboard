# Two questions:
#   1. Which machines really have a problem, once wear and item type are accounted for?
#   2. When should a drill bit be replaced to keep the total cost lowest?
suppressPackageStartupMessages({library(dplyr); library(ggplot2); library(splines)})
set.seed(2025)

jobs  <- read.csv("data/clean/jobs.csv")
tools <- read.csv("data/clean/tools.csv")
jobs$date_made  <- as.Date(jobs$date_made)
jobs$machine_id <- relevel(factor(jobs$machine_id), ref = "M01")
# The monthly chart shows M05 changing in September, so it gets its own term.
jobs$m05_late <- as.integer(jobs$machine_id == "M05" & jobs$date_made >= as.Date("2025-09-01"))

# ---- 1. Logistic regression ------------------------------------------------
fit <- glm(cbind(defects, quantity - defects) ~ ns(holes_before_job, 4) + item_type +
             machine_id + m05_late, family = binomial, data = jobs)
est <- summary(fit)$coefficients
odds <- data.frame(term = rownames(est), odds_ratio = exp(est[, 1]),
                   low = exp(est[, 1] - 1.96 * est[, 2]), high = exp(est[, 1] + 1.96 * est[, 2]),
                   p_value = est[, 4], row.names = NULL) |> filter(!grepl("Intercept|ns\\(", term))
write.csv(odds, "data/odds_ratios.csv", row.names = FALSE)
print(odds, digits = 3)
cat("Dispersion:", round(sum(residuals(fit, "pearson")^2) / fit$df.residual, 2), "\n")

# ---- 2. Monte Carlo: one run = one year of jobs ----------------------------
COST_BIT <- 60; COST_CHANGE <- 30; COST_DEFECT <- 25     # assumptions, in dollars
HOLES <- c(A = 3, B = 4, C = 5)
N_JOBS <- nrow(jobs); RUNS <- 200
MAX_WEAR <- max(jobs$holes_before_job)

grid <- expand.grid(holes_before_job = 0:MAX_WEAR, item_type = c("A", "B", "C"))
grid$machine_id <- factor("M01", levels = levels(jobs$machine_id)); grid$m05_late <- 0
p <- matrix(predict(fit, grid, type = "response"), ncol = 3)

# How bits are changed today: the wear at the start of each replaced bit's last job
current <- jobs |> filter(tool_id %in% tools$tool_id[tools$date_replaced != ""]) |>
  group_by(tool_id) |> summarise(limit = max(holes_before_job) + 1) |> pull(limit)

simulate_year <- function(limit = NULL) {
  pick <- sample.int(N_JOBS, N_JOBS, replace = TRUE)
  qty  <- jobs$quantity[pick]; item <- match(jobs$item_type[pick], names(HOLES))
  holes <- qty * HOLES[item]; wear <- integer(N_JOBS); w <- 0; bits <- 1
  lim <- if (is.null(limit)) sample(current, 1) else limit
  for (k in seq_len(N_JOBS)) {
    if (w >= lim) { w <- 0; bits <- bits + 1; if (is.null(limit)) lim <- sample(current, 1) }
    wear[k] <- w; w <- w + holes[k]
  }
  defects <- rbinom(N_JOBS, qty, p[cbind(pmin(wear, MAX_WEAR) + 1, item)])
  c(bits = bits, defects = sum(defects), units = sum(qty),
    cost = bits * (COST_BIT + COST_CHANGE) + sum(defects) * COST_DEFECT)
}
summarise_runs <- function(m, limit) data.frame(limit = limit, cost = mean(m["cost", ]),
  low = quantile(m["cost", ], .05), high = quantile(m["cost", ], .95),
  bits = mean(m["bits", ]), defect_pct = 100 * sum(m["defects", ]) / sum(m["units", ]))

limits <- seq(400, 1400, 100)
sim <- bind_rows(lapply(limits, \(L) summarise_runs(replicate(RUNS, simulate_year(L)), L)))
now <- summarise_runs(replicate(RUNS, simulate_year()), NA)
write.csv(rbind(sim, now), "data/replacement_simulation.csv", row.names = FALSE)
print(rbind(sim, now), digits = 5, row.names = FALSE)

best <- sim[which.min(sim$cost), ]
k <- \(x) paste0("$", round(x / 1000), "k")
g <- ggplot(sim, aes(limit, cost)) +
  geom_hline(yintercept = now$cost, colour = "#666666", linetype = "dashed", linewidth = .5) +
  annotate("text", x = 900, y = now$cost, label = paste("How bits are changed today:", k(now$cost)),
           vjust = -0.7, size = 3.9, colour = "#666666") +
  geom_ribbon(aes(ymin = low, ymax = high), fill = "#cce3fd") +
  geom_line(colour = "#257de0", linewidth = .9) + geom_point(colour = "#257de0", size = 2.2) +
  geom_point(data = best, colour = "white", fill = "#f47230", shape = 21, size = 4.5, stroke = 1) +
  annotate("text", x = best$limit, y = best$low, label = paste0("Lowest: ", k(best$cost), " at ", best$limit, " holes"),
           vjust = 2.2, size = 3.9, fontface = "bold", colour = "#191919") +
  scale_y_continuous(labels = k, limits = c(min(sim$low) * .9, max(now$cost, sim$high) * 1.05)) +
  scale_x_continuous(breaks = seq(400, 1400, 200)) +
  labs(title = paste("Replacing drill bits at about", best$limit, "holes costs the least"),
       subtitle = "Yearly cost of bits, changeovers and defects. Band covers 90% of 200 simulated years.",
       x = "Replace the bit after this many holes", y = NULL,
       caption = "Simulated data. Assumes $60 per bit, $30 per changeover and $25 per defective unit.") +
  theme_minimal(base_size = 13, base_family = "Inter") +
  theme(plot.title = element_text(face = "bold", colour = "#191919"), plot.title.position = "plot",
        plot.subtitle = element_text(colour = "#666666"), plot.caption = element_text(colour = "#666666"),
        panel.grid.minor = element_blank(), panel.grid.major.x = element_blank(),
        axis.text = element_text(colour = "#666666"), axis.title = element_text(colour = "#666666"),
        plot.margin = margin(16, 20, 12, 16))
ggsave("charts/bit_replacement_cost.png", g, width = 9, height = 5.2, dpi = 200, bg = "white")

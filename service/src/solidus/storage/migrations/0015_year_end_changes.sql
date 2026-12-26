CREATE TABLE year_end_change (
    ticker TEXT COLLATE "C" NOT NULL,
    year_before INTEGER NOT NULL,
    ended DATE NOT NULL,
    year_after INTEGER NOT NULL,
    started DATE NOT NULL,
    ended_after DATE NOT NULL,
    PRIMARY KEY (ticker, year_after)
);

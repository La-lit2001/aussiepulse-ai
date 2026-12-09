# How I would explain AussiePulse

Say this in order. It is one path, from the raw file to the forecast error.

I built a small price platform for one ABS series: monthly All groups CPI for Australia. The question is what the index did, and whether I can point at the file the number came from. Based on Australian Bureau of Statistics data.

**Bronze.** I download the ABS file and save it unchanged. The price stays text, such as `100.97`. A checksum sits beside the file. If I load the same file twice, the database does not store a second copy.

**Silver.** I check each row. A good row has a real month and a price that can be read as a number. That number is stored on the first day of the month. A bad row is listed with a reason, and the original line is left in bronze. December 2025 is the number **100.97**.

**Gold.** For each checked month I look up the same month one year earlier. December 2025 was **100.97**. December 2024 was **97.31**. That is a rise of **3.66** points, or **3.7612%**. A dbt test fails if that percent moves. The page and the question box only repeat a stored row, and they name the month. If the month is missing, they do not invent a number.

**Guess.** The next month is not from the ABS. I add the last year-ago change to the latest index. **100.97** plus **3.66** is **104.6300** for January 2026. The page says this is a guess, not an ABS figure.

**Error.** When a later file contains January 2026, I subtract. If the real index is **105.10**, the forecast error is **0.4700**. That difference is not an ABS figure. The question box quotes **105.10** and does not quote the error.

Airflow only starts the daily script at 7:00 Sydney time. Spark only re-reads the raw file and checks that December 2025 is still 100.97. PostgreSQL holds the tables. I would not call this a bank system. It is one series, on a laptop, with the official number kept separate from the guess.

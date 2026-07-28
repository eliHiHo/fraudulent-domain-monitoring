from shared.persistence.adapter import (
    DBAdapter,
    Order,
    OrderLog,
    ScrapeResult,
    ScoreResult,
    SimilarityResult,
)
from typing import List, Callable, Optional
from shared.logic.sharedconfig import SharedConfig
import time
from peewee import (
    OperationalError,
    Model,
    IntegerField,
    AutoField,
    CharField,
    BooleanField,
    ForeignKeyField,
    BigIntegerField,
    BlobField,
    Check,
    TextField,
    fn,
    SQL,
)
from playhouse.mysql_ext import MariaDBConnectorDatabase

from shared.persistence.objects import ComponentResult

db = MariaDBConnectorDatabase(
    SharedConfig.DB_DATABASE,
    host=SharedConfig.DB_HOST,
    port=SharedConfig.DB_PORT,
    user=SharedConfig.DB_USER,
    password=SharedConfig.DB_PASSWORD,
)


class BaseModel(Model):
    class Meta:
        database = db


class LongBlobField(BlobField):
    field_type = "LONGBLOB"


class LongTextField(TextField):
    field_type = "LONGTEXT"


class Orders(BaseModel):
    id = AutoField(primary_key=True)
    assigned_worker = IntegerField(default=-1)
    url = CharField(max_length=2000)
    is_trustworthy = BooleanField()
    is_finished = BooleanField(default=False)


def map_order_safe(ord: Orders):
    if ord is not None:
        return Order(
            id=ord.id,
            worker_id=ord.assigned_worker,
            url=ord.url,
            is_trustworthy=ord.is_trustworthy,
            is_finished=ord.is_finished,
        )
    return None


class Scrapes(BaseModel):
    id = AutoField(primary_key=True)
    order = ForeignKeyField(Orders)
    url = CharField(max_length=2000)
    is_trustworthy = BooleanField()  # Legacy scrape trust state persisted for compatibility.
    timestamp = BigIntegerField()
    html_blob = LongBlobField()


def map_scrape_safe(scr: Scrapes):
    if scr is not None:
        return ScrapeResult(
            id=scr.id,
            order_id=scr.order_id,
            url=scr.url,
            html_blob=scr.html_blob,
            timestamp=scr.timestamp,
            is_trustworthy=scr.is_trustworthy,
        )
    return None


class Scores(BaseModel):
    id = AutoField(primary_key=True)
    order = ForeignKeyField(Orders)
    risk_score = IntegerField(constraints=[Check("risk_score >= 0 AND risk_score <= 100")])


class ComponentScores(BaseModel):
    id = AutoField(primary_key=True)
    score = ForeignKeyField(Scores)
    scorer_name = CharField(max_length=100)
    risk_score = IntegerField(constraints=[Check("risk_score >= 0 AND risk_score <= 100")])


def map_score_safe(score: Scores):
    if score is not None:
        components = [
            ComponentResult(
                scorer_name=c.scorer_name,
                risk_score=c.risk_score,
                id=c.id,
                score_id=score.id,
            )
            for c in ComponentScores.select().where(ComponentScores.score == score.id)
        ]
        return ScoreResult(
            id=score.id,
            risk_score=score.risk_score,
            component_scores=components,
            order_id=score.order_id,
        )
    return None


class Similarities(BaseModel):
    id = AutoField(primary_key=True)
    scrape1 = ForeignKeyField(Scrapes)
    scrape2 = ForeignKeyField(Scrapes)
    url_similarity = IntegerField(constraints=[Check("url_similarity >= 0 AND url_similarity <= 100")])
    website_similarity = IntegerField(constraints=[Check("website_similarity >= 0 AND website_similarity <= 100")])

    class Meta:
        constraints = [Check("scrape1_id < scrape2_id")]  # implicit a != b and forced ordering


def map_similarity_safe(sim: Similarities):
    if sim is not None:
        return SimilarityResult(
            id=sim.id,
            id1=sim.scrape1_id,
            id2=sim.scrape2_id,
            url_similarity=sim.url_similarity,
            website_similarity=sim.website_similarity,
        )
    return None


class OrderLogs(BaseModel):
    id = AutoField(primary_key=True)
    order = ForeignKeyField(Orders, null=True)
    scrape = ForeignKeyField(Scrapes, null=True)
    score = ForeignKeyField(Scores, null=True)
    log = LongTextField(default='{"log": []}', constraints=[Check("JSON_VALID(log)")])
    success = BooleanField(default=True)


def map_log_safe(log: OrderLogs):
    if log is not None:
        return OrderLog(
            log=log.log,
            success=log.success,
            id=log.id,
            order_id=log.order_id,
            scrape_id=log.scrape_id,
            score_id=log.score_id,
        )
    return None


class MariaDB(DBAdapter):
    def __init__(self, allow_setup: bool):
        while True:
            try:
                db.connect(reuse_if_open=True)
                if (Orders.table_exists() and Scrapes.table_exists() and Scores.table_exists()
                        and ComponentScores.table_exists() and Similarities.table_exists() and OrderLogs.table_exists()):
                    break
                elif (allow_setup):
                    self.init_db()
                    break
                else:
                    raise OperationalError  # lazy jump to below
            except OperationalError:
                print("DB is not up", flush=True)
                time.sleep(2)

    def close(self):
        db.close()

    def init_db(self):
        db.create_tables([Orders, Scrapes, Scores, ComponentScores, Similarities, OrderLogs])

    def wipe_db(self):
        db.drop_tables(
            [OrderLogs, Similarities, ComponentScores, Scores, Scrapes, Orders],
            safe=True,
        )

    def get_order(self, id) -> Optional[Order]:
        return map_order_safe(Orders.get_or_none(Orders.id == id))

    def create_order(self, domain, is_trustworthy=False) -> Order:
        ord = Orders.select().where(Orders.url == domain, Orders.is_finished == False).first()
        if ord is not None:
            return map_order_safe(ord)
        else:
            order_id = Orders.insert({Orders.url: domain, Orders.is_trustworthy: is_trustworthy}).execute()
            OrderLogs.insert({OrderLogs.order_id: order_id}).execute()
            return self.get_order(order_id)

    def get_orders(self) -> List[Order]:
        return [map_order_safe(ord) for ord in Orders.select().order_by(Orders.id)]

    def claim_order(self, worker_id: int) -> Optional[Order]:
        ord = Orders.select().join(Scrapes, on=(Scrapes.order_id == Orders.id)).where(Orders.assigned_worker == worker_id, Orders.is_finished == False).order_by(Orders.id).limit(1).first()
        if ord is not None:
            return map_order_safe(ord)

        with db.atomic():
            row = (
                Orders.select()
                .where(
                    Orders.assigned_worker == Orders.assigned_worker.default,
                    Orders.is_finished == False,
                )
                .order_by(Orders.id)
                .limit(1)
                .for_update(skip_locked=True)
                .first()
            )
            if row is not None:
                row.assigned_worker = worker_id
                row.save()
                return map_order_safe(row)
            else:
                return None

    def fulfil_order(
        self,
        order: Order,
        scrape_result: ScrapeResult,
        score_result: ScoreResult,
        similarity_results: List[SimilarityResult] = None,
    ) -> Order:
        if similarity_results is None:
            similarity_results = []
        scrape_id = None
        if scrape_result is not None:
            scrape_id = Scrapes.insert(
                {
                    Scrapes.url: scrape_result.url,
                    Scrapes.html_blob: scrape_result.html_blob,
                    Scrapes.order_id: order.id,
                    Scrapes.timestamp: scrape_result.timestamp,
                    Scrapes.is_trustworthy: order.is_trustworthy,
                }
            ).execute()

        score_id = None
        if score_result is not None:
            score_id = Scores.insert(
                {
                    Scores.order_id: order.id,
                    Scores.risk_score: score_result.risk_score,
                }
            ).execute()

        if score_result is not None and score_result.component_scores is not None:
            component_result = score_result.component_scores

            for component_score in component_result:
                ComponentScores.insert(
                    {
                        ComponentScores.score: score_id,
                        ComponentScores.risk_score: component_score.risk_score,
                        ComponentScores.scorer_name: component_score.scorer_name,
                    }
                ).execute()



        if scrape_result is not None and similarity_results:
            for similarity_result in similarity_results:
                scrape1_id = similarity_result.id1 or scrape_id
                scrape2_id = similarity_result.id2
                if scrape1_id is None or scrape2_id is None:
                    continue
                if scrape1_id == scrape2_id:
                    continue
                if scrape1_id > scrape2_id:
                    scrape1_id, scrape2_id = scrape2_id, scrape1_id

                Similarities.insert(
                    {
                        Similarities.scrape1_id: scrape1_id,
                        Similarities.scrape2_id: scrape2_id,
                        Similarities.url_similarity: similarity_result.url_similarity,
                        Similarities.website_similarity: similarity_result.website_similarity,
                    }
                ).execute()

        OrderLogs.update({OrderLogs.scrape_id: scrape_id, OrderLogs.score_id: score_id}).where(OrderLogs.order_id == order.id).execute()
        Orders.update({Orders.is_finished: True}).where(Orders.id == order.id).execute()

    def get_log(self, order: Order) -> Optional[OrderLog]:
        if order is not None:
            return map_log_safe(OrderLogs.get_or_none(OrderLogs.order_id == order.id))
        else:
            return None

    def update_log(self, order: Order, update_callback: Callable[[str, bool], tuple[str, bool]]) -> OrderLog:
        log = OrderLogs.select().where(OrderLogs.order_id == order.id).limit(1).for_update().first()
        log.log, log.success = update_callback(log.log, log.success)
        log.save()
        return map_log_safe(log)

    def get_scrape(self, id) -> Optional[ScrapeResult]:
        return map_scrape_safe(Scrapes.get_or_none(Scrapes.id == id))

    def get_scrape_from_order(self, order_id) -> Optional[ScrapeResult]:
        return map_scrape_safe(Scrapes.get_or_none(Scrapes.order_id == order_id))

    def get_scrapes(self, domain: str) -> List[ScrapeResult]:
        return [map_scrape_safe(scr) for scr in Scrapes.select().where(Scrapes.url == domain)]

    def get_trustworthy_domains(self) -> List[str]:
        return [scr.url for scr in Scrapes.select().where(Scrapes.is_trustworthy).order_by(Scrapes.url)]

    def get_stale_scrapes(self, max_age, only_trustworthy, only_non_trustworthy) -> List[ScrapeResult]:
        assert not (only_non_trustworthy and only_trustworthy)  # only max one allowed to be True

        sub = Scrapes.select(Scrapes.url, fn.MAX(Scrapes.timestamp).alias("ts")).group_by(Scrapes.url)
        main = (
            Scrapes.select(
                Scrapes.id,
                Scrapes.order_id,
                Scrapes.url,
                Scrapes.html_blob,
                Scrapes.timestamp,
                Scrapes.is_trustworthy,
            )
            .join(sub, on=((Scrapes.url == sub.c.url) & (Scrapes.timestamp == sub.c.ts)))
            .where(Scrapes.timestamp < (int(time.time()) - max_age))
        )

        if only_trustworthy:
            main = main.where(Scrapes.is_trustworthy == 1)
        elif only_non_trustworthy:
            main = main.where(Scrapes.is_trustworthy == 0)

        return [map_scrape_safe(scr) for scr in main]

    def get_recent_trustworthy_scrapes(self) -> List[ScrapeResult]:
        return self.get_stale_scrapes(0, only_trustworthy=True, only_non_trustworthy=False)

    def get_score_from_order(self, order_id) -> Optional[ScoreResult]:
        return map_score_safe(Scores.get_or_none(Scores.order_id == order_id))

    def get_similarities_for_scrape(self, scrape_id: int) -> List[SimilarityResult]:
        return [
            map_similarity_safe(sim)
            for sim in Similarities.select()
            .where(
                (Similarities.scrape1_id == scrape_id)
                | (Similarities.scrape2_id == scrape_id)
            )
            .order_by(Similarities.website_similarity.desc())
        ]

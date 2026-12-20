
import grpc

import view_pb2
import view_pb2_grpc


def run():

    channel = grpc.insecure_channel(
        "localhost:5059"
    )

    stub = view_pb2_grpc.ViewServiceStub(
        channel
    )

    request = view_pb2.ViewRequest(
        blog_id=0,
        start_date="1405-09-01",
        end_date="1405-09-22"
    )

    try:

        response = stub.GetDailyViews(request)

        print("\n========== View Statistics ==========")

        print("Total Views:", response.total_views)

        print("Highest Views:", response.highest_views)

        print("Lowest Views:", response.lowest_views)

        print("Average Views:", response.average_view)

        print("\n========== View Details ==========")

        for item in response.items:

            print("-------------------------")

            print("Date:", item.date)

            print("End Date:", item.end_date)

            print("Weekday:", item.weekday)

            print("Views:", item.views)

    except grpc.RpcError as error:

        print("gRPC Error:", error.code())

        print("Details:", error.details())

    finally:

        channel.close()


if __name__ == "__main__":
    run()
